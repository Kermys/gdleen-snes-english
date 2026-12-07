#!/usr/bin/env python3
"""LZSS System Dialogue Reinserter for Gdleen (SNES) — ResID 162 (orig Bank $0A blk 0).

Translates all 119 system dialogues (Inns, Male/Female Shopkeepers, Gavana Temple,
Medics, Pawnshop/Vault, Field/Chest/Revival prompts):
- Lints all 119 entries in script/system_msgs_en.json against script/system_msgs_jp.json
- Compresses into fresh expanded LoROM Bank $23 (0x118000..0x11FFFF) via native
  LZSS resource table ResID 162 ($00:E674 + 162 / $00:E724 + 162) — zero ASM!
- Updates all 119 24-bit WRAM dialogue pointers in Bank $03 (0x1EEDD..0x1F042,
  $7E:7000 base) so every single system prompt lands on its exact English byte offset.
"""

import json
import re
import struct
from collections import Counter
from pathlib import Path

import gdleen_lzss
import gdleen_tbl
from dump_script import REV_CTRL_MAP

ROOT = Path(__file__).resolve().parent.parent
SYS_JP_PATH = ROOT / "script" / "system_msgs_jp.json"
SYS_EN_PATH = ROOT / "script" / "system_msgs_en.json"

RES_BANK_TABLE = 0x6674
RES_IDX_TABLE = 0x6724
SYS_RES_ID = 162
SYS_TARGET_BANK = 0x23  # Expanded 2 MB ROM free bank ($23:8000-$23:FFFF)
SYS_PTR_TABLE_START = 0x1EEDD  # 119 x 3-byte 24-bit WRAM pointers ($7E:7000 base)
WRAM_BASE = 0x7000

TAG_RE = re.compile(r"\{([A-Z0-9_:]+)\}")
ALLOWED_CHARS = set(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 !\"'()+,-./:?&$~"
)


def _extract_ctrl_tags(text: str) -> Counter:
    tags = TAG_RE.findall(text)
    return Counter(t for t in tags if t != "NL" and not t.startswith("RAW:"))


def lint_system_msg(idx: int, jp: str, en: str) -> list[str]:
    errs = []
    if not en.startswith("{NL}"):
        errs.append(f"sys[{idx}]: must start with {{NL}}")
    if not en.endswith("{END}"):
        errs.append(f"sys[{idx}]: must end with {{END}}")
    if "{NL}{FF:FC}" in en:
        errs.append(f"sys[{idx}]: {{NL}} immediately before {{FF:FC}}")
    if _extract_ctrl_tags(jp) != _extract_ctrl_tags(en):
        errs.append(
            f"sys[{idx}]: tag mismatch JP={dict(_extract_ctrl_tags(jp))} EN={dict(_extract_ctrl_tags(en))}"
        )

    # Check line width (<= 26 chars, counting {FF:00..03} as 8, {FF:05..06} as 5)
    for seg in re.split(r"\{(?:NL|WAIT|END|FF:FC)\}", en):
        vis_len = 0
        pos = 0
        while pos < len(seg):
            if seg[pos] == "{":
                m = TAG_RE.match(seg, pos)
                if not m:
                    errs.append(f"sys[{idx}]: malformed tag at {seg[pos:pos+12]!r}")
                    break
                tag = m.group(1)
                if tag.startswith("FF:"):
                    code = int(tag[3:], 16)
                    if code <= 0x03:
                        vis_len += 8
                    elif code in (0x05, 0x06):
                        vis_len += 5
                pos = m.end()
            else:
                ch = seg[pos]
                if ch not in ALLOWED_CHARS:
                    errs.append(f"sys[{idx}]: disallowed char {ch!r}")
                vis_len += 1
                pos += 1
        if vis_len > 26:
            errs.append(f"sys[{idx}]: line width {vis_len} > 26: {seg!r}")
    return errs


def encode_system_msg(text: str) -> bytes:
    out = bytearray()
    pos = 0
    n = len(text)
    while pos < n:
        if text[pos] == "{":
            m = TAG_RE.match(text, pos)
            if not m:
                raise ValueError(f"Malformed tag at pos {pos}")
            tag = m.group(1)
            if tag in REV_CTRL_MAP:
                out.append(0xFF)
                out.append(REV_CTRL_MAP[tag])
            elif tag.startswith("FF:"):
                out.append(0xFF)
                out.append(int(tag[3:], 16))
            else:
                raise ValueError(f"Unknown tag {{{tag}}}")
            pos = m.end()
        else:
            b = gdleen_tbl.EN_CHAR_TO_BYTE[text[pos]]
            out.append((b + 0x20) & 0xFF)
            pos += 1
    return bytes(out)


def apply_system_translations(rom: bytearray) -> dict:
    """Lint, LZSS-pack all 119 system dialogues into Bank $23, and update Bank $03 WRAM pointers."""
    sys_jp = json.loads(SYS_JP_PATH.read_text(encoding="utf-8"))
    sys_en = json.loads(SYS_EN_PATH.read_text(encoding="utf-8"))

    all_errs = []
    raw_out = bytearray()
    new_offsets: list[int] = []

    for entry in sys_jp:
        idx = entry["id"]
        key = str(idx)
        if key not in sys_en:
            all_errs.append(f"sys[{idx}]: missing translation")
            continue
        en_txt = sys_en[key]
        all_errs.extend(lint_system_msg(idx, entry["jp"], en_txt))
        new_offsets.append(len(raw_out))
        raw_out += encode_system_msg(en_txt)

    if all_errs:
        raise ValueError(
            f"System dialogue lint failed ({len(all_errs)} errors):\n  "
            + "\n  ".join(all_errs[:20])
        )

    comp = gdleen_lzss.compress_block(bytes(raw_out))
    check_dec, _ = gdleen_lzss.decompress_block(comp, 0)
    assert check_dec == bytes(raw_out), "System dialogue LZSS roundtrip failed!"
    assert len(rom) >= (SYS_TARGET_BANK + 1) * 0x8000, "ROM must be 2 MB before reinsert_system"

    # Write single-block Bank $23 (2-byte relative ptr = 0x0002 + compressed payload)
    boff = SYS_TARGET_BANK * 0x8000
    rom[boff : boff + 0x8000] = b"\xFF" * 0x8000
    struct.pack_into("<H", rom, boff, 2)
    rom[boff + 2 : boff + 2 + len(comp)] = comp

    # Repoint native LZSS ResID 162 -> Bank $23, block 0
    rom[RES_BANK_TABLE + SYS_RES_ID] = SYS_TARGET_BANK
    rom[RES_IDX_TABLE + SYS_RES_ID] = 0

    # Update all 119 24-bit WRAM pointers in Bank $03 (0x1EEDD..0x1F042)
    for idx, new_rel in enumerate(new_offsets):
        p_off = SYS_PTR_TABLE_START + idx * 3
        assert rom[p_off + 2] == 0x7E, f"Unexpected WRAM bank byte at {p_off:#X}"
        new_addr = WRAM_BASE + new_rel
        rom[p_off] = new_addr & 0xFF
        rom[p_off + 1] = (new_addr >> 8) & 0xFF

    return {
        "bank": f"${SYS_TARGET_BANK:02X}",
        "dialogues": len(new_offsets),
        "raw_bytes": len(raw_out),
        "comp_bytes": len(comp),
        "free_bytes": 0x8000 - (2 + len(comp)),
    }
