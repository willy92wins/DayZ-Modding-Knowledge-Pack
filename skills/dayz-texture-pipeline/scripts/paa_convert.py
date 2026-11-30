#!/usr/bin/env python3
"""Wrap an external ImageToPAA converter without accepting bad output.

The converter is injected by the caller (a sequence command, an executable
path, or a ``.py`` helper run with the current interpreter), so this module
never searches for, installs or substitutes a tool. A conversion only counts
as successful when the process exits zero *and* leaves a non-empty destination;
a stale destination or a partial write is always removed before the caller
sees an error.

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
import subprocess
import sys
from pathlib import Path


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
    shrinking it. ``max_dim`` rejects a result that would exceed it on either
    axis.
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
        raise ValueError(
            f"{result[0]}x{result[1]} exceeds max_dim {max_dim}"
        )
    return result


def _remove(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def _resolve_prefix(tool) -> list[str]:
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


def convert(
    source: str | Path,
    dest: str | Path,
    *,
    tool,
    timeout: float = 300,
) -> Path:
    """Convert *source* to *dest* with the injected converter command.

    Raises ``FileNotFoundError`` for a missing source or a missing single-file
    tool, and ``PaaConvertError`` on timeout, non-zero exit, or a missing or
    empty destination. An existing destination never survives a failed call.
    """
    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(f"source file not found: {source_path}")

    prefix = _resolve_prefix(tool)

    dest_path = Path(dest)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    _remove(dest_path)

    command = prefix + [str(source_path), str(dest_path)]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        _remove(dest_path)
        stderr = exc.stderr or ""
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        raise PaaConvertError(
            f"converter timeout after {timeout}s: {stderr}"
        ) from exc
    except OSError as exc:
        _remove(dest_path)
        raise PaaConvertError(f"converter could not be run: {exc}") from exc

    if result.returncode != 0:
        _remove(dest_path)
        raise PaaConvertError(
            f"converter failed with exit status {result.returncode}: "
            f"{result.stderr}"
        )

    if not dest_path.exists() or dest_path.stat().st_size == 0:
        _remove(dest_path)
        raise PaaConvertError(
            f"converter exited with status {result.returncode} but produced "
            f"no output: {result.stderr}"
        )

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
