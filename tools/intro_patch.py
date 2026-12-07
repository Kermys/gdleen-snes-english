#!/usr/bin/env python3
"""Opening Intro Cutscene Graphics Patcher for Gdleen (SNES).

Translates the pre-rendered 4bpp Japanese opening cutscene screens:
- res_id 157 / 158 (orig Bank $08 blk 1+2): Spaceship warp-out alert & cockpit alarm
- res_id 154 / 155 (orig Bank $0F blk 16+17): Post-crash Gdleen narrative scroll

Packs the 4 repacked LZSS blocks cleanly into expanded LoROM Bank $22
(zero-ASM via the native resource tables at $00:E674 / $00:E724), leaving
original Banks $08 and $0F completely untouched.
"""

import struct
import gdleen_lzss
import font_patch

RES_BANK_TABLE = 0x6674   # $00:E674 (176 bytes)
RES_IDX_TABLE = 0x6724    # $00:E724 (176 bytes)
INTRO_TARGET_BANK = 0x22  # Expanded 2 MB ROM free bank ($22:8000-$22:FFFF)

# Bank $08 blk 2 (Cockpit scene): 28 chars max (cols 2..29), rows 20..26
COCKPIT_SCREENS = {
    0: [
        (21, 2, '"What the--?!"'),
        (23, 2, '"An uncharted planet right'),
        (25, 2, ' in our warp-out zone?!"'),
    ],
    2: [
        (22, 4, ":- COLLISION COURSE! -:"),
        (24, 4, ":- EJECT IMMEDIATELY! -:"),
    ],
}

# Bank $0F blk 17 (Post-crash narrative scroll): 26 chars max (cols 3..28)
SCROLL_SCREENS = {
    0: [
        (23, 3, "Stranded on Gdleen, Ryu"),
        (26, 3, "braved the strange forest"),
        (29, 3, "to find a way back home."),
    ],
    1: [
        (0, 3, "All he salvaged from the"),
        (3, 3, "ship were a few pieces of"),
        (6, 3, "gear and basic supplies."),
        (11, 3, "Burned into Ryu's memory"),
        (14, 3, "was the bizarre shape of"),
        (17, 3, "Gdleen as he went down."),
        (22, 3, "No natural world looks like"),
        (25, 3, "that. Someone here must"),
        (28, 3, "have the tech to get home."),
    ],
    2: [
        (1, 3, "Clinging to that hope, Ryu"),
        (4, 3, "stepped onto Gdleen's soil."),
    ],
}


def _extract_ascii_1bpp(orig_rom: bytes) -> dict[str, list[int]]:
    """Build 8x8 1bpp glyph map from Bank $15 uppercase/symbols + font_patch lowercase."""
    boff = 0x15 * 0x8000
    ptr0 = struct.unpack_from("<H", orig_rom, boff)[0]
    dec0, _ = gdleen_lzss.decompress_block(orig_rom, boff + ptr0)

    def get_slot(slot: int) -> list[int]:
        off = font_patch.FONT_BASE_IN_BLOCK0 + slot * 16
        return [dec0[off + r * 2 + 1] for r in range(8)]

    glyphs: dict[str, list[int]] = {" ": [0] * 8}
    # Uppercase A-Z: slots 0x21..0x3A
    for i in range(26):
        glyphs[chr(ord("A") + i)] = get_slot(0x21 + i)
    # Digits 0-9: slots 0x10..0x19
    for i in range(10):
        glyphs[str(i)] = get_slot(0x10 + i)
    # Punctuation from Bank $15
    punct_slots = {
        "!": 0x01,
        '"': 0x02,
        ",": 0x0C,
        "-": 0x0D,
        ".": 0x0E,
        "/": 0x0F,
        ":": 0x1A,
        "?": 0x1F,
    }
    for ch, slot in punct_slots.items():
        glyphs[ch] = get_slot(slot)
    # Lowercase a-z + apostrophe from font_patch
    for i in range(26):
        glyphs[chr(ord("a") + i)] = font_patch.LOWERCASE_GLYPHS_1BPP[0x60 + i]
    glyphs["'"] = font_patch.LOWERCASE_GLYPHS_1BPP[0x7A]
    return glyphs


def _to_intro_4bpp(rows_1bpp: list[int]) -> bytes:
    """Convert 8x8 1bpp glyph to Gdleen intro 4bpp tile (bg=color 1, fg=color 3)."""
    out = bytearray(32)
    for r, val in enumerate(rows_1bpp):
        out[r * 2] = 0xFF
        out[r * 2 + 1] = val
    # Planes 2 & 3 stay 0x00
    return bytes(out)


def _get_orig_block(orig_rom: bytes, bank: int, idx: int) -> bytes:
    base = bank * 0x8000
    ptr = struct.unpack_from("<H", orig_rom, base + idx * 2)[0]
    return gdleen_lzss.decompress_block(orig_rom, base + ptr)[0]


def patch_intro_cutscene(rom: bytearray, orig_rom: bytes) -> dict:
    """Patch opening cockpit & post-crash scroll graphics into expanded Bank $22."""
    glyphs = _extract_ascii_1bpp(orig_rom)

    # --- 1. Cockpit scene: Bank $08 blk 1 (tiles) + blk 2 (tilemap) ---
    b8_tiles = bytearray(_get_orig_block(orig_rom, 0x08, 1))
    b8_tm = bytearray(_get_orig_block(orig_rom, 0x08, 2))

    # Collect portrait tiles (rows 0..17 across all 3 screens) so we never touch them
    protected = {0x0A3}
    for s in range(3):
        for r in range(18):
            for c in range(32):
                v = struct.unpack_from("<H", b8_tm, s * 2048 + (r * 32 + c) * 2)[0]
                protected.add(v & 0x3FF)

    # Collect unique characters needed for cockpit screens
    cockpit_chars = sorted({ch for lines in COCKPIT_SCREENS.values() for _, _, txt in lines for ch in txt if ch != " "})
    free_slots = [t for t in range(1, len(b8_tiles) // 32) if t not in protected]
    assert len(free_slots) >= len(cockpit_chars), "Not enough free tile slots in Bank $08 blk 1"

    b8_char_to_tile = {" ": 0x0A3}
    for ch, tid in zip(cockpit_chars, free_slots):
        b8_tiles[tid * 32 : (tid + 1) * 32] = _to_intro_4bpp(glyphs[ch])
        b8_char_to_tile[ch] = tid

    # Clear text rows (19..27) and write English lines in screens 0 and 2
    for scr_idx, lines in COCKPIT_SCREENS.items():
        for r in range(19, 28):
            for c in range(32):
                struct.pack_into("<H", b8_tm, scr_idx * 2048 + (r * 32 + c) * 2, 0x00A3)
        for r, col, txt in lines:
            assert col + len(txt) <= 31, f"Cockpit line too wide: {txt}"
            for i, ch in enumerate(txt):
                tid = b8_char_to_tile[ch]
                struct.pack_into("<H", b8_tm, scr_idx * 2048 + (r * 32 + col + i) * 2, tid)

    # --- 2. Post-crash scroll: Bank $0F blk 16 (tiles) + blk 17 (tilemap) ---
    bf_tiles = bytearray(_get_orig_block(orig_rom, 0x0F, 16))
    bf_tm = bytearray(_get_orig_block(orig_rom, 0x0F, 17))

    scroll_chars = sorted({ch for lines in SCROLL_SCREENS.values() for _, _, txt in lines for ch in txt if ch != " "})
    assert len(scroll_chars) <= 47, f"Too many unique scroll chars ({len(scroll_chars)} > 47)"
    bf_char_to_tile = {" ": 0x001}
    # Preserve tiles 0x000..0x1C1 (planet/stars/SETA PRESENTS 'N','T') and 0x1F1..0x1FF;
    # place ASCII strictly in original JP scroll text slots 0x1C2..0x1F0 (47 slots).
    for idx_c, ch in enumerate(scroll_chars):
        tid = 0x1C2 + idx_c
        bf_tiles[tid * 32 : (tid + 1) * 32] = _to_intro_4bpp(glyphs[ch])
        bf_char_to_tile[ch] = tid
    # Keep unused text slots clean (bg color 1)
    for tid in range(0x1C2 + len(scroll_chars), 0x1F1):
        bf_tiles[tid * 32 : (tid + 1) * 32] = _to_intro_4bpp([0] * 8)

    # Clear text rows in screens 0..2 with attr 0x0800 | tile 0x001 (preserving screen 3 / non-text tiles)
    for scr_idx in (0, 1, 2):
        for i in range(1024):
            off = scr_idx * 2048 + i * 2
            cur_tid = struct.unpack_from("<H", bf_tm, off)[0] & 0x3FF
            if cur_tid >= 0x1C2 and cur_tid != 0x1F1:
                struct.pack_into("<H", bf_tm, off, 0x0801)
    for scr_idx, lines in SCROLL_SCREENS.items():
        for r, col, txt in lines:
            assert col + len(txt) <= 31, f"Scroll line too wide: {txt}"
            for i, ch in enumerate(txt):
                tid = bf_char_to_tile[ch]
                struct.pack_into("<H", bf_tm, scr_idx * 2048 + (r * 32 + col + i) * 2, 0x0800 | tid)

    # --- 3. Compress all 4 blocks and pack into expanded Bank $22 ---
    blocks = [
        (154, gdleen_lzss.compress_block(bytes(bf_tiles)), bytes(bf_tiles)),
        (155, gdleen_lzss.compress_block(bytes(bf_tm)), bytes(bf_tm)),
        (157, gdleen_lzss.compress_block(bytes(b8_tiles)), bytes(b8_tiles)),
        (158, gdleen_lzss.compress_block(bytes(b8_tm)), bytes(b8_tm)),
    ]
    # Roundtrip verify
    for res_id, comp, raw in blocks:
        dec, _ = gdleen_lzss.decompress_block(comp, 0)
        assert dec == raw, f"Intro LZSS roundtrip failed for res_id={res_id}"

    # Ensure ROM is at least 2 MB (0x200000) so Bank $22 (0x110000..0x117FFF) exists
    assert len(rom) >= (INTRO_TARGET_BANK + 1) * 0x8000, "ROM must be expanded to 2 MB before intro_patch"

    bank_off = INTRO_TARGET_BANK * 0x8000
    header_size = len(blocks) * 2
    total_size = header_size + sum(len(c) for _, c, _ in blocks)
    assert total_size <= 0x8000, f"Bank $22 overflow: {total_size} > 32768"

    # Zero Bank $22 and write pointer table + compressed payloads
    rom[bank_off : bank_off + 0x8000] = b"\x00" * 0x8000
    cursor = header_size
    for blk_idx, (res_id, comp, _) in enumerate(blocks):
        struct.pack_into("<H", rom, bank_off + blk_idx * 2, cursor)
        rom[bank_off + cursor : bank_off + cursor + len(comp)] = comp
        cursor += len(comp)
        # Repoint native LZSS resource table
        rom[RES_BANK_TABLE + res_id] = INTRO_TARGET_BANK
        rom[RES_IDX_TABLE + res_id] = blk_idx

    return {
        "bank": f"${INTRO_TARGET_BANK:02X}",
        "total_bytes": total_size,
        "free_bytes": 0x8000 - total_size,
        "sizes": {res_id: len(comp) for res_id, comp, _ in blocks},
    }
