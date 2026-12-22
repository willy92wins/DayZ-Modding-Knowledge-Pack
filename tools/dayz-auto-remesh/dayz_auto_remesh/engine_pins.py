"""Pinned Instant Meshes downloads for the open backend.

Standard library only. Nothing here executes the downloaded binary. The
pinned SHA-256 is the hash of the ZIP, checked before the archive is opened;
the binary's own SHA-256 is recorded in ``engine.json`` next to the executable
and re-checked before every ``run --backend open``.

The archive is never redistributed by this repository: the user downloads it
with an explicit ``fetch-engine`` command.
"""

import hashlib
import io
import json
import os
import sys
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone

HOST = "instant-meshes.s3.eu-central-1.amazonaws.com"

PINS = {
    "windows": {
        "url": (
            "https://instant-meshes.s3.eu-central-1.amazonaws.com/"
            "Release/instant-meshes-windows.zip"
        ),
        "zip_sha256": (
            "c9f6217e83ea90f98a8cd54cf82dac88420df20cf197e7a4ef2bef81c5ae068d"
        ),
        "member": "Instant Meshes.exe",
    },
    "linux": {
        "url": (
            "https://instant-meshes.s3.eu-central-1.amazonaws.com/"
            "instant-meshes-linux.zip"
        ),
        "zip_sha256": (
            "0ca8b7126f0e4cef89b02bf2febb9ca3f9a27c893445696bfc660868eccb7c0c"
        ),
        "member": "Instant Meshes",
    },
    "macos": {
        "url": (
            "https://instant-meshes.s3.eu-central-1.amazonaws.com/"
            "instant-meshes-macos.zip"
        ),
        "zip_sha256": (
            "adc1932b8bcd6c16959159d803b3de95bc386557300e1b66f8501d7e5144b4c4"
        ),
        "member": "Instant Meshes.app/Contents/MacOS/Instant Meshes",
    },
}

ENGINE_PINS = PINS
PLATFORMS = ("windows", "linux", "macos")
ENGINE_NAME = "Instant Meshes"


class EngineFetchError(Exception):
    """A download, hash or archive member failed before anything was installed."""

    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(message)


def detect_platform():
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def default_engine_dir(platform=None):
    platform = platform or detect_platform()
    if platform == "windows":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local"
        )
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.join(
            os.path.expanduser("~"), ".cache"
        )
    return os.path.join(base, "dayz-auto-remesh", "engine")


def member_parts(member):
    """Return the safe path parts of an archive member or raise."""

    if not member:
        raise EngineFetchError("MEMBER_UNSAFE", "the pinned member is empty")
    value = str(member)
    if value.startswith(("/", "\\")):
        raise EngineFetchError(
            "MEMBER_UNSAFE", "absolute archive member: %r" % (value,)
        )
    normalised = value.replace("\\", "/")
    if normalised.startswith("/") or (
        len(normalised) > 1 and normalised[1] == ":"
    ):
        raise EngineFetchError(
            "MEMBER_UNSAFE", "absolute archive member: %r" % (value,)
        )
    parts = normalised.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise EngineFetchError(
            "MEMBER_UNSAFE", "unsafe archive member: %r" % (value,)
        )
    return parts


def installed_engine_path(platform=None, dest=None):
    """Return the binary path fetch-engine would install for ``platform``."""

    if platform in (None, "auto"):
        platform = detect_platform()
    if platform not in PINS:
        raise EngineFetchError(
            "UNSUPPORTED_PLATFORM", "unsupported platform: %s" % (platform,)
        )
    root = dest or default_engine_dir(platform)
    return os.path.join(root, *member_parts(PINS[platform]["member"]))


def engine_json_path(binary_path):
    return os.path.join(os.path.dirname(os.path.abspath(binary_path)),
                        "engine.json")


def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while True:
            chunk = stream.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def read_engine_json(binary_path):
    path = engine_json_path(binary_path)
    try:
        with open(path, "r", encoding="utf-8") as stream:
            value = json.load(stream)
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _open(url, opener):
    if opener is not None:
        return opener(url)
    return urllib.request.urlopen(url)


def _download_to(url, target, opener):
    digest = hashlib.sha256()
    response = _open(url, opener)
    try:
        if isinstance(response, (bytes, bytearray)):
            chunks = iter([bytes(response)])
        elif hasattr(response, "read"):
            chunks = iter(lambda: response.read(1024 * 1024), b"")
        else:
            chunks = iter([bytes(response)])
        with open(target, "wb") as stream:
            for chunk in chunks:
                if not chunk:
                    continue
                digest.update(chunk)
                stream.write(chunk)
    finally:
        close = getattr(response, "close", None)
        if callable(close):
            close()
    return digest.hexdigest()


def fetch_engine(platform=None, dest=None, opener=None):
    """Download, verify and extract the pinned engine; return the binary path.

    ``opener`` is injected by the tests: a callable taking the URL and
    returning a readable binary stream. The binary is never executed.
    """

    if platform in (None, "auto"):
        platform = detect_platform()
    if platform not in PINS:
        raise EngineFetchError(
            "UNSUPPORTED_PLATFORM", "unsupported platform: %s" % (platform,)
        )
    pin = PINS[platform]
    root = os.path.abspath(dest or default_engine_dir(platform))

    handle, archive_path = tempfile.mkstemp(
        prefix="instant-meshes-", suffix=".zip"
    )
    os.close(handle)
    try:
        actual = _download_to(pin["url"], archive_path, opener)
        if actual.lower() != pin["zip_sha256"].lower():
            raise EngineFetchError(
                "ZIP_HASH_MISMATCH",
                "zip sha256 %s does not match the pinned %s; nothing installed"
                % (actual, pin["zip_sha256"]),
            )
        parts = member_parts(pin["member"])
        if not zipfile.is_zipfile(archive_path):
            raise EngineFetchError(
                "ZIP_INVALID", "the downloaded file is not a ZIP archive"
            )
        with zipfile.ZipFile(archive_path, "r") as archive:
            names = archive.namelist()
            if pin["member"] not in names:
                raise EngineFetchError(
                    "MEMBER_MISSING",
                    "the pinned member %r is not in the archive"
                    % (pin["member"],),
                )
            for name in names:
                if name.endswith(("/", "\\")):
                    continue
                member_parts(name)
            binary_path = os.path.join(root, *parts)
            parent = os.path.dirname(binary_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with archive.open(pin["member"], "r") as source, open(
                binary_path, "wb"
            ) as target:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
    finally:
        try:
            os.remove(archive_path)
        except OSError:
            pass

    if os.name != "nt":
        os.chmod(binary_path, 0o755)

    metadata = {
        "platform": platform,
        "url": pin["url"],
        "zip_sha256": pin["zip_sha256"],
        "binary_sha256": sha256_file(binary_path),
        "fetched_utc": datetime.now(timezone.utc).replace(
            microsecond=0
        ).isoformat(),
    }
    path = engine_json_path(binary_path)
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        json.dump(metadata, stream, indent=1, sort_keys=True)
        stream.write("\n")
    return binary_path


def fetch_engine_from_bytes(platform, archive_bytes, dest, opener=None):
    """Convenience wrapper used by tests to feed a complete archive."""

    return fetch_engine(
        platform=platform,
        dest=dest,
        opener=opener if opener is not None
        else (lambda url: io.BytesIO(archive_bytes)),
    )
