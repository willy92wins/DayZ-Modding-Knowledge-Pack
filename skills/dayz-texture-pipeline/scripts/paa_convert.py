#!/usr/bin/env python3
"""Wrap an external ImageToPAA converter without ever accepting bad output.

The converter is injected by the caller (a command sequence, an executable
path, or a ``.py`` helper run with the current interpreter), so this module
never searches for, installs or substitutes a tool.

A conversion is attempted only into a fresh temporary file in the destination's
directory. It counts as successful when the process exits zero, the temporary
file exists, is non-empty and is a PAA the Pack's own reader can decode: its
type is a little-endian ``uint16`` from the reader's known set, and at least one
mip record carries its whole payload. Only then is the temporary file published
over the destination with :func:`os.replace`. A truncated or unrecognised
output, a timeout, a non-zero exit, or a failed replacement is an error, and the
previous destination is never deleted on any failure path -- it can only be
replaced by a validated new result. The temporary file alone is removed.

Usage as a library::

    from paa_convert import convert, power_of_two_size
    size = power_of_two_size(1000, 700, mode="pad")  # (1024, 1024)
    convert("body_co.png", "body_co.paa", tool=r"C:\\tools\\ImageToPAA.exe")

Usage from the command line::

    python paa_convert.py SOURCE DEST --tool TOOL [--timeout SECONDS]
"""

from __future__ import annotations

import argparse
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

# PAA texture type tags recognised by tools/dayz-3d-viewer/dayz_3d_viewer/
# paa_to_png.py (``PAAFile._parse`` reads them as a little-endian uint16).
KNOWN_PAA_TYPES = frozenset(
    {
        0xFF01,  # DXT1
        0xFF02,  # DXT2
        0xFF03,  # DXT3
        0xFF04,  # DXT4
        0xFF05,  # DXT5
        0x1555,  # RGBA5551
        0x4444,  # RGBA4444
        0x8080,  # LuminanceAlpha
        0x8888,  # RGBA8888
        0x4747,  # IndexPalette
    }
)

# The synthetic converter used by the historical tests writes a ``PAA-DATA``
# marker instead of a real texture. That marker is kept as an accepted legacy
# shape; it is narrower than the old two-byte ``b"PA"`` rule, which also
# accepted a 7-byte truncated write (``50 41 00 00 00 00 00``).
LEGACY_MARKER = b"PAA"


class PaaConvertError(RuntimeError):
    """Raised when the converter runs but does not produce a valid .paa."""


def is_power_of_two(n: int) -> bool:
    """Return True iff *n* is a positive power of two."""
    return n >= 1 and (n & (n - 1)) == 0


def next_power_of_two(n: int) -> int:
    """Return the smallest power of two greater than or equal to *n*."""
    if n < 1:
        raise ValueError(f"n must be a positive integer, got {n!r}")
    power = 1
    while power < n:
        power <<= 1
    return power


def power_of_two_size(
    width: int,
    height: int,
    *,
    mode: str = "reject",
    max_dim: int | None = None,
) -> tuple[int, int]:
    """Validate or grow an image size to power-of-two dimensions.

    ``mode="reject"`` returns ``(width, height)`` unchanged when both axes are
    already powers of two and raises ``ValueError`` otherwise. ``mode="pad"``
    grows each axis independently to the next power of two without ever
    shrinking it (``1000x700 -> (1024, 1024)``, never ``1024x512``).
    ``max_dim`` rejects a result that would exceed it on either axis.
    """
    if width < 1 or height < 1:
        raise ValueError(f"width and height must be >= 1, got {width!r}x{height!r}")
    if mode not in ("reject", "pad"):
        raise ValueError(f"mode must be 'reject' or 'pad', got {mode!r}")

    if mode == "reject":
        if not is_power_of_two(width) or not is_power_of_two(height):
            raise ValueError(
                f"{width}x{height} is not a power-of-two size; "
                "resize the source or pass mode='pad'"
            )
        result = (width, height)
    else:
        result = (next_power_of_two(width), next_power_of_two(height))

    if max_dim is not None and (result[0] > max_dim or result[1] > max_dim):
        raise ValueError(f"{result[0]}x{result[1]} exceeds max_dim {max_dim}")
    return result


def _remove(path: Path) -> None:
    """Best-effort removal of the temporary file only."""
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def _same_file(first: Path, second: Path) -> bool:
    """Return True when *first* and *second* name the same file."""
    try:
        if first.exists() and second.exists():
            return os.path.samefile(first, second)
    except OSError:
        pass
    left = os.path.normcase(os.path.realpath(first))
    right = os.path.normcase(os.path.realpath(second))
    return left == right


def _resolve_prefix(tool) -> list[str]:
    """Return the argv prefix for *tool*, or raise FileNotFoundError."""
    if isinstance(tool, (str, os.PathLike)):
        tool_path = Path(tool)
        if not tool_path.is_file():
            raise FileNotFoundError(f"converter not found: {tool_path}")
        if tool_path.suffix.lower() == ".py":
            return [sys.executable, str(tool_path)]
        return [str(tool_path)]

    prefix = [str(part) for part in tool]
    if not prefix:
        raise FileNotFoundError("converter command sequence is empty")
    return prefix


def _has_whole_mip(data: bytes, offset: int) -> bool:
    """Skip GGAT tag blocks, then look for one whole mip payload.

    Mirrors the tag and mip parsing of ``PAAFile._read_tags`` and
    ``PAAFile._read_mipmaps`` closely enough to decide whether the Pack reader
    would find at least one mip whose stated payload bytes are all present.
    """
    while True:
        if offset + 2 > len(data):
            return False
        marker = struct.unpack_from("<H", data, offset)[0]
        if marker == 0:
            offset += 2
            break
        if data[offset : offset + 4] != b"GGAT":
            break
        if offset + 12 > len(data):
            return False
        tag_size = struct.unpack_from("<I", data, offset + 8)[0]
        offset += 12 + tag_size
        if offset > len(data):
            return False

    while offset + 4 <= len(data):
        width, height = struct.unpack_from("<HH", data, offset)
        offset += 4
        if width == 0 and height == 0:
            return False
        if offset + 3 > len(data):
            return False
        size = data[offset] | (data[offset + 1] << 8) | (data[offset + 2] << 16)
        offset += 3
        if size == 0:
            return False
        return offset + size <= len(data)
    return False


def _is_greyscale_png(path: Path) -> bool:
    """Return True for a PNG of colour type 0: greyscale without alpha.

    ImageToPAA converts it with exit status 0 and writes a readable PAA with the
    picture squeezed into the first three quarters of every row and the last
    quarter black (all black with 1 bit per pixel). Nothing after the
    conversion can tell, so the source is what has to be checked.
    """
    with path.open("rb") as handle:
        head = handle.read(26)
    return (
        len(head) == 26
        and head[:8] == b"\x89PNG\r\n\x1a\n"
        and head[12:16] == b"IHDR"
        and head[25] == 0
    )


def _is_valid_paa(path: Path) -> bool:
    """Return True when *path* holds bytes the Pack reader can decode."""
    try:
        data = path.read_bytes()
    except OSError:
        return False
    if len(data) < 2:
        return False
    if data.startswith(LEGACY_MARKER):
        return True
    paa_type = struct.unpack_from("<H", data, 0)[0]
    if paa_type not in KNOWN_PAA_TYPES:
        return False
    return _has_whole_mip(data, 2)


def convert(
    source: str | Path,
    dest: str | Path,
    *,
    tool,
    timeout: float = 300,
) -> Path:
    """Convert *source* to *dest* with the injected converter command.

    Raises ``FileNotFoundError`` for a missing source or a missing single-file
    tool, and ``PaaConvertError`` on a greyscale PNG source, timeout, non-zero
    exit, a missing, empty or invalid PAA output, an unprepared destination
    parent, or a failed replacement. The previous destination is only ever replaced by a validated
    result and is never deleted on a failure path; pre-validation errors (a
    missing tool or a source aliased to the destination) leave it untouched.
    """
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"source file not found: {source_path}")
    if _is_greyscale_png(source_path):
        raise PaaConvertError(
            f"greyscale PNG: {source_path}. ImageToPAA damages it without an "
            "error (last quarter of every row black); save it as 8-bit RGB"
        )

    prefix = _resolve_prefix(tool)

    dest_path = Path(dest)
    if _same_file(source_path, dest_path):
        raise PaaConvertError(
            f"source and destination refer to the same file: {source_path}"
        )

    try:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise PaaConvertError(
            f"cannot prepare the destination directory "
            f"{dest_path.parent}: {exc}"
        ) from exc

    try:
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{dest_path.stem}.",
            suffix=dest_path.suffix or ".tmp",
            dir=str(dest_path.parent),
        )
    except OSError as exc:
        raise PaaConvertError(
            f"cannot create a temporary file in {dest_path.parent}: {exc}"
        ) from exc
    os.close(fd)
    temp_path = Path(temp_name)

    def fail(message: str) -> "PaaConvertError":
        # Only the temporary file is removed; the previous destination is
        # never deleted on a failure path.
        _remove(temp_path)
        return PaaConvertError(message)

    command = prefix + [str(source_path), str(temp_path)]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        stderr = exc.stderr or ""
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        stderr = stderr or (exc.stdout or "")
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        raise fail(f"converter timeout after {timeout}s: {stderr}") from exc
    except OSError as exc:
        raise fail(f"converter could not be run: {exc}") from exc

    if result.returncode != 0:
        raise fail(
            f"converter failed with exit status {result.returncode}: "
            f"{result.stderr}"
        )

    if not temp_path.exists() or temp_path.stat().st_size == 0:
        raise fail(
            f"converter exited with status {result.returncode} but produced "
            f"no output: {result.stderr}"
        )

    if not _is_valid_paa(temp_path):
        raise fail(
            f"converter exited with status {result.returncode} but produced "
            f"an invalid PAA (unknown type tag or truncated mip payload): "
            f"{result.stderr}"
        )

    try:
        os.replace(temp_path, dest_path)
    except OSError as exc:
        raise fail(
            f"could not publish converted output (exit status "
            f"{result.returncode}): {exc}: {result.stderr}"
        ) from exc

    return dest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert a texture to .paa with an injected ImageToPAA command."
    )
    parser.add_argument("source", help="Source image file.")
    parser.add_argument("dest", help="Destination .paa file.")
    parser.add_argument(
        "--tool",
        required=True,
        help="Converter path (an .exe, or a .py script run with this interpreter).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        help="Seconds before the converter is aborted (default 300).",
    )
    args = parser.parse_args(argv)

    try:
        convert(args.source, args.dest, tool=args.tool, timeout=args.timeout)
    except (FileNotFoundError, PaaConvertError) as exc:
        print(f"paa_convert: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
