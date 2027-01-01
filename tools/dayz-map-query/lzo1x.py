"""LZO1X decompression (pure Python, fail closed).

`decompress(data, expected_size)` decodes one complete LZO1X stream: the initial
literal run, token-level literal runs, M1/M2/M3/M4 matches, the special 3-byte
M2 match that follows a literal run, and the end marker.  Every read of the
input, every write to the output and every back reference is bounds checked;
overlapping matches are copied byte by byte.  Anything malformed raises
LzoError, never IndexError or another exception.
"""

from __future__ import annotations


class LzoError(ValueError):
    """The LZO1X stream is malformed, truncated, or does not match expected_size."""


_M2_MAX_OFFSET = 0x800


def decompress(data: bytes, expected_size: int) -> bytes:
    """Decompress a complete LZO1X stream into exactly expected_size bytes."""
    if expected_size < 0:
        raise LzoError(f"expected_size must not be negative: {expected_size}")
    n = len(data)
    ip = 0
    out = bytearray()

    def byte() -> int:
        nonlocal ip
        if ip >= n:
            raise LzoError("unexpected end of LZO1X input")
        value = data[ip]
        ip += 1
        return value

    def u16() -> int:
        nonlocal ip
        if ip + 2 > n:
            raise LzoError("unexpected end of LZO1X input (16-bit offset)")
        value = data[ip] | (data[ip + 1] << 8)
        ip += 2
        return value

    def literals(count: int) -> None:
        nonlocal ip
        if ip + count > n:
            raise LzoError(f"literal run of {count} byte(s) runs past the end of the input")
        if len(out) + count > expected_size:
            raise LzoError(
                f"literal run of {count} byte(s) overruns the expected output size {expected_size}"
            )
        out.extend(data[ip:ip + count])
        ip += count

    def match_copy(offset: int, length: int) -> None:
        produced = len(out)
        if offset <= 0 or offset > produced:
            raise LzoError(
                f"match offset {offset} is outside the {produced} byte(s) already produced"
            )
        if produced + length > expected_size:
            raise LzoError(
                f"match of {length} byte(s) overruns the expected output size {expected_size}"
            )
        start = produced - offset
        if offset >= length:
            out.extend(out[start:start + length])
        else:
            for index in range(length):
                out.append(out[start + index])

    def extended(base: int) -> int:
        total = 0
        while True:
            value = byte()
            if value:
                return total + base + value
            total += 255

    def finish() -> bytes:
        if ip != n:
            raise LzoError(f"{n - ip} byte(s) left after the LZO1X end marker")
        if len(out) != expected_size:
            raise LzoError(f"decompressed {len(out)} byte(s), expected {expected_size}")
        return bytes(out)

    def matches(t: int) -> bytes | None:
        """Decode matches until one carries no trailing literals.

        Returns the finished output at the end marker, None when the match
        chain ends and a top-level token (literal run) follows.
        """
        while True:
            if t >= 64:  # M2: 3..8 bytes, 1..2048 back
                match_copy(1 + ((t >> 2) & 7) + (byte() << 3), (t >> 5) + 1)
            elif t >= 32:  # M3: 3.. bytes, 1..16384 back
                length = t & 31
                if length == 0:
                    length = extended(31)
                match_copy(1 + (u16() >> 2), length + 2)
            elif t >= 16:  # M4: 16384..49151 back, or the end marker
                high = (t & 8) << 11
                length = t & 7
                if length == 0:
                    length = extended(7)
                low = u16() >> 2
                if high == 0 and low == 0:
                    if length != 1 or (data[ip - 2] & 3) != 0:
                        raise LzoError("malformed LZO1X end marker")
                    return finish()
                match_copy(high + low + 0x4000, length + 2)
            else:  # M1: 2 bytes, 1..1024 back
                match_copy(1 + (t >> 2) + (byte() << 2), 2)
            trailing = data[ip - 2] & 3
            if trailing == 0:
                return None
            literals(trailing)
            t = byte()

    def literal_run_or_match(t: int) -> bytes | None:
        """Token read right after a literal run ("first literal run")."""
        if t >= 16:
            return matches(t)
        # The 3-byte M2 match that can only follow a literal run: 2049..3072 back.
        match_copy(1 + _M2_MAX_OFFSET + (t >> 2) + (byte() << 2), 3)
        trailing = data[ip - 2] & 3
        if trailing == 0:
            return None
        literals(trailing)
        return matches(byte())

    if n == 0:
        raise LzoError("empty LZO1X input")
    first = byte()
    if first > 17:
        count = first - 17
        literals(count)
        result = matches(byte()) if count < 4 else literal_run_or_match(byte())
        if result is not None:
            return result
    else:
        ip = 0
    while True:
        t = byte()
        if t >= 16:
            result = matches(t)
            if result is not None:
                return result
            continue
        if t == 0:
            t = extended(15)
        literals(t + 3)
        result = literal_run_or_match(byte())
        if result is not None:
            return result
