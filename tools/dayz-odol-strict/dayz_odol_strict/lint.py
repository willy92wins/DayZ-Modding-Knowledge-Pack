"""Post-Binarize checks on one ODOL model.

The rules are pure functions over the facts the isolated worker extracts.
Severity follows what the models of DayZ 1.30 themselves show (README, "Lint"):
``error`` never fires on them, ``warning`` fires on a few, so it is a lead and
not a verdict, and ``note`` is common there and only worth a look.
"""
import os
from pathlib import Path
import struct
import tempfile

from .errors import OdolStrictError
from .inspect import DEFAULT_BACKEND_MANIFEST
from .manifest import verify_backend_manifest
from .preflight import preflight_odol_bytes
from .worker import invoke_lint_worker


SOURCE_IMAGES = (
    ".tga", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".psd",
)
_MESSAGES = {
    "LINT_ANIMATION_FILLER_AXIS": (
        "the axis is the one Binarize fills in when it does not find the "
        "axis selection in the Memory LOD"
    ),
    "LINT_ANIMATION_MOVES_NOTHING": (
        "no vertex or proxy follows the animated bone; the selection may be "
        "missing or misspelled in the model"
    ),
    "LINT_ANIMATION_NO_SOURCE": "the animation has no source",
    "LINT_BAD_SKIN_WEIGHTS": "skin weight records are impossible",
    "LINT_DRIVE_PATH": "the path carries a drive letter",
    "LINT_EMPTY_MATERIAL": (
        "the material has no shader, texture or surface; Binarize may not "
        "have found the .rvmat (compare with its text before concluding)"
    ),
    "LINT_LOD_UNREADABLE": "the LOD cannot be read",
    "LINT_MISSING_FILE": "the referenced file is not under any given root",
    "LINT_NON_FINITE_VERTEX": "vertex positions are NaN or infinite",
    "LINT_NOT_BINARIZED": "the model is MLOD: Binarize did not process it",
    "LINT_SOURCE_TEXTURE": "the texture is a source image, not .paa",
}
_WARNINGS = {
    "LINT_ANIMATION_FILLER_AXIS",
    "LINT_DRIVE_PATH",
    "LINT_EMPTY_MATERIAL",
    "LINT_NOT_BINARIZED",
    "LINT_SOURCE_TEXTURE",
}
_NOTES = {"LINT_ANIMATION_MOVES_NOTHING"}
_ORDER = ("error", "warning", "note")


def _severity(code):
    if code in _NOTES:
        return "note"
    return "warning" if code in _WARNINGS else "error"


class _Findings:
    def __init__(self):
        self._items = {}

    def add(self, code, subject, lod=None):
        key = (code, subject.replace("/", "\\").lower())
        item = self._items.setdefault(key, {"subject": subject, "lods": set()})
        if lod is not None:
            item["lods"].add(lod)

    def result(self):
        values = [
            {
                "code": code,
                "lods": sorted(item["lods"]),
                "message": _MESSAGES[code],
                "severity": _severity(code),
                "subject": item["subject"],
            }
            for (code, _), item in self._items.items()
        ]
        return sorted(
            values,
            key=lambda v: (
                _ORDER.index(v["severity"]), v["code"], v["subject"]
            ),
        )


def lint_facts(facts, exists=None):
    """Return the findings for one model's facts.

    ``exists`` is an optional ``path -> bool``; without it no reference is
    reported as missing.
    """
    found = _Findings()
    for index in facts["lod_errors"]:
        found.add("LINT_LOD_UNREADABLE", "lod %s" % index, int(index))
    for index, lod in enumerate(facts["lods"]):
        if lod is None:
            continue
        if lod["non_finite_vertices"]:
            found.add("LINT_NON_FINITE_VERTEX", "vertices", index)
        if lod["bad_weight_records"]:
            found.add("LINT_BAD_SKIN_WEIGHTS", "weights", index)
        for material in lod["materials"]:
            if material["empty"] and material["name"]:
                found.add("LINT_EMPTY_MATERIAL", material["name"], index)
        images = lod["textures"] + lod["stage_textures"]
        for path in images:
            if not path.startswith("#") and \
                    path.lower().endswith(SOURCE_IMAGES):
                found.add("LINT_SOURCE_TEXTURE", path, index)
        others = [item["name"] for item in lod["materials"]] + lod["surfaces"]
        references = [(path, False) for path in images + others]
        references += [(path, True) for path in lod["proxies"]]
        for path, is_proxy in references:
            if not path or path.startswith("#"):
                continue
            if path[1:2] == ":":
                found.add("LINT_DRIVE_PATH", path, index)
                continue
            if exists is None:
                continue
            leaf = path.replace("/", "\\").rsplit("\\", 1)[-1]
            if is_proxy and "." not in leaf:
                path += ".p3d"
            if not exists(path):
                found.add("LINT_MISSING_FILE", path, index)
    for animation in facts["animations"]:
        if animation["filler_axis"]:
            found.add("LINT_ANIMATION_FILLER_AXIS", animation["name"])
        if not animation["moves"]:
            found.add("LINT_ANIMATION_MOVES_NOTHING", animation["name"])
        if not animation["source"]:
            found.add("LINT_ANIMATION_NO_SOURCE", animation["name"])
    return found.result()


def path_checker(roots, packed=()):
    """``path -> bool`` over folders that stand for ``P:\\`` and packed names."""
    folders = [Path(root) for root in roots]
    for folder in folders:
        if not folder.is_dir():
            raise OdolStrictError(
                "ODOL_INPUT_INVALID", "a --root folder does not exist"
            )
    cache = {_key(name): True for name in packed}

    def exists(path):
        relative = path.replace("\\", "/").lstrip("/")
        key = _key(path)
        if key not in cache:
            cache[key] = any((root / relative).is_file() for root in folders)
        return cache[key]

    return exists


def _key(path):
    return path.replace("\\", "/").strip("/").lower()


def read_models(path):
    """Return ``[(name, bytes)]`` from a .p3d, a .pbo or a folder."""
    return _read_input(path)[0]


def _read_input(path):
    """Models, and the full names of everything a .pbo packs."""
    source = Path(path)
    try:
        if source.is_dir():
            files = sorted(
                item for item in source.rglob("*")
                if item.suffix.lower() == ".p3d" and item.is_file()
            )
            return [
                (item.relative_to(source).as_posix(), item.read_bytes())
                for item in files
            ], []
        if source.suffix.lower() == ".pbo":
            return _read_pbo(source.read_bytes())
        return [(source.name, source.read_bytes())], []
    except OSError:
        raise OdolStrictError("ODOL_INPUT_INVALID", "input cannot be read")


def _read_pbo(data):
    def text(at):
        end = data.index(b"\0", at)
        return data[at:end].decode("utf-8", errors="replace"), end + 1

    entries = []
    prefix = ""
    try:
        at = 0
        while True:
            name, at = text(at)
            method, original, _, _, size = struct.unpack_from("<4s4I", data, at)
            at += 20
            if not name and method == b"sreV":
                while True:
                    key, at = text(at)
                    if not key:
                        break
                    value, at = text(at)
                    if key.lower() == "prefix":
                        prefix = value + "/"
                continue
            if not name:
                break
            entries.append((name, method, original, size))
    except (ValueError, struct.error):
        raise OdolStrictError("ODOL_INPUT_INVALID", "PBO header is invalid")
    models = []
    for name, method, original, size in entries:
        if name.lower().endswith(".p3d"):
            if method != b"\0\0\0\0" or at + size > len(data):
                raise OdolStrictError(
                    "ODOL_INPUT_INVALID",
                    "PBO holds a compressed or truncated model: unpack it",
                )
            models.append((name.replace("\\", "/"), data[at:at + size]))
        at += size
    return models, [prefix + entry[0] for entry in entries]


def lint_path(path, backend_root, roots=(), backend_manifest=None):
    models, packed = _read_input(path)
    if not models:
        raise OdolStrictError("ODOL_INPUT_INVALID", "input holds no .p3d")
    exists = path_checker(roots, packed) if roots else None
    backend = verify_backend_manifest(
        backend_root, backend_manifest or DEFAULT_BACKEND_MANIFEST
    )
    reports = {}
    with tempfile.TemporaryDirectory(prefix="dayz-odol-lint-") as directory:
        pending = []
        for name, data in models:
            if data.startswith(b"MLOD"):
                found = _Findings()
                found.add("LINT_NOT_BINARIZED", "model")
                reports[name] = {"findings": found.result(), "version": None}
                continue
            try:
                preflight = preflight_odol_bytes(data)
            except OdolStrictError as error:
                reports[name] = {
                    "error": error.code, "findings": [], "version": None,
                }
                continue
            target = Path(directory) / ("%d.p3d" % len(pending))
            target.write_bytes(preflight["payload"])
            pending.append((name, preflight["version"], target))
        results = invoke_lint_worker(
            [os.fspath(item[2]) for item in pending], backend
        ) if pending else []
        for (name, version, _), facts in zip(pending, results):
            if facts is None:
                reports[name] = {
                    "error": "ODOL_BACKEND_FAILURE",
                    "findings": [],
                    "version": version,
                }
            else:
                reports[name] = {
                    "findings": lint_facts(facts, exists), "version": version,
                }
    ordered = [dict(reports[name], model=name) for name, _ in models]
    every = [item for report in ordered for item in report["findings"]]
    return {
        "errors": sum(item["severity"] == "error" for item in every),
        "models": ordered,
        "notes": sum(item["severity"] == "note" for item in every),
        "schema_version": "dayz-odol-lint-v1",
        "unreadable": sum("error" in report for report in ordered),
        "warnings": sum(item["severity"] == "warning" for item in every),
    }
