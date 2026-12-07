#!/usr/bin/env python3
"""Gdleen (SNES) LZSS Decompressor & Compressor.

Format verified 100% byte-for-byte against live WRAM (0x07000+):
- 2-byte little-endian uncompressed size header (uint16)
- Flag byte (MSB-first, bit 7 -> bit 0):
  - 0: 1 literal byte
  - 1: 2-byte backreference (b0, b1):
       length = (b0 & 0x0F) + 3          (3..18 bytes)
       dist   = (((b0 & 0xF0) << 4) | b1) + 1  (1..4096 bytes)
"""

import struct


def decompress_raw(data: bytes, start: int, target_size: int) -> tuple[bytes, int]:
    """Decompress `target_size` bytes starting at `start` (without size header).
    Returns (decompressed_bytes, end_offset_in_data).
    """
    out = bytearray()
    p = start
    n = len(data)
    while len(out) < target_size and p < n:
        flags = data[p]
        p += 1
        for bit in range(7, -1, -1):
            if len(out) >= target_size or p >= n:
                break
            if (flags >> bit) & 1:
                if p + 1 >= n:
                    raise ValueError(f"Truncated LZSS backref at 0x{p:X}")
                b0 = data[p]
                b1 = data[p + 1]
                p += 2
                length = (b0 & 0x0F) + 3
                dist = (((b0 & 0xF0) << 4) | b1) + 1
                for _ in range(length):
                    if len(out) >= target_size:
                        break
                    out.append(out[-dist] if dist <= len(out) else 0x00)
            else:
                out.append(data[p])
                p += 1
    return bytes(out), p


def decompress_block(data: bytes, header_offset: int) -> tuple[bytes, int]:
    """Decompress a size-prefixed LZSS block starting at `header_offset`.
    Returns (decompressed_bytes, end_offset_in_data).
    """
    target_size = struct.unpack_from("<H", data, header_offset)[0]
    return decompress_raw(data, header_offset + 2, target_size)


def _find_best_match(raw: bytes, pos: int, n: int) -> tuple[int, int]:
    """Find longest (length, dist) match in [pos-4096, pos), including overlapping RLE."""
    best_len = 0
    best_dist = 0
    win_start = max(0, pos - 4096)
    max_len = min(18, n - pos)
    if max_len < 3:
        return 0, 0
    # 1. Check overlapping RLE (dist=1..4)
    for r_dist in (1, 2, 3, 4):
        if pos >= r_dist:
            r_len = 0
            while r_len < max_len and raw[pos + r_len] == raw[pos + r_len - r_dist]:
                r_len += 1
            if r_len > best_len:
                best_len = r_len
                best_dist = r_dist
    # 2. Full sliding-window search using 3-byte prefix
    if best_len < max_len:
        prefix = raw[pos : pos + 3]
        cur = raw.rfind(prefix, win_start, pos)
        while cur != -1:
            dist = pos - cur
            length = 3
            while length < max_len and raw[cur + length] == raw[pos + length]:
                length += 1
            if length > best_len:
                best_len = length
                best_dist = dist
                if best_len == max_len:
                    break
            cur = raw.rfind(prefix, win_start, cur)
    return best_len, best_dist


def compress_block(raw: bytes) -> bytes:
    """Compress `raw` into Gdleen LZSS format with 2-byte LE uncompressed size header (lazy matching)."""
    n = len(raw)
    if n > 0xFFFF:
        raise ValueError(f"Block too large for 16-bit size header: {n}")

    out = bytearray(struct.pack("<H", n))
    pos = 0
    while pos < n:
        flag_idx = len(out)
        out.append(0)
        flags = 0
        for bit in range(7, -1, -1):
            if pos >= n:
                break
            best_len, best_dist = _find_best_match(raw, pos, n)
            # Lazy matching: if next position yields a strictly longer match, emit 1 literal instead
            if 3 <= best_len < 18 and pos + 1 < n:
                next_len, _ = _find_best_match(raw, pos + 1, n)
                if next_len > best_len + 1:
                    best_len = 0

            if best_len >= 3:
                flags |= 1 << bit
                d = best_dist - 1
                b0 = ((d >> 4) & 0xF0) | ((best_len - 3) & 0x0F)
                b1 = d & 0xFF
                out.append(b0)
                out.append(b1)
                pos += best_len
            else:
                out.append(raw[pos])
                pos += 1
        out[flag_idx] = flags
    return bytes(out)
