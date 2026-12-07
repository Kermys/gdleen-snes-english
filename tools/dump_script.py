#!/usr/bin/env python3
"""Full script & table extractor for Gdleen (SNES).

Extracts:
1. script/story_jp.json  - All 34 LZSS-compressed story dialogue blocks (Bank $0E[0..17] & $0F[0..15])
                           with lossless tagged text encoding and 100% roundtrip verification.
2. script/tables_jp.json - All uncompressed Bank $09 / $0A tables:
                           - Party & Enemy names (fixed 16-byte stride: 8B dakuten + 8B text)
                           - Items, Weapons, Armor, Spells, Ailments (fixed 16-byte stride)
                           - Location names (variable, FF-terminated)
                           - Field & Item action messages (Bank $0A, variable, FF-terminated)
"""

import json
import re
import struct
from pathlib import Path

import gdleen_lzss
import gdleen_tbl

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "rom" / "Gdleen (Japan) (Rev 1).sfc"
OUT_STORY = ROOT / "script" / "story_jp.json"
OUT_TABLES = ROOT / "script" / "tables_jp.json"

CTRL_MAP = {
    0x08: "GREEN",
    0x09: "RED",
    0x0A: "WHITE",
    0xFD: "NL",
    0xFE: "WAIT",
    0xFF: "END",
}
REV_CTRL_MAP = {v: k for k, v in CTRL_MAP.items()}

# Reverse map for +0x20 story encoding (strictly 1-to-1 by byte value)
STORY_BYTE_TO_STR = {}
STR_TO_STORY_BYTE = {}
for b, ch in gdleen_tbl.BYTE_TO_CHAR.items():
    sb = (b + 0x20) & 0xFF
    if sb == 0xFF:
        continue
    # Avoid duplicate char collisions in reverse map (e.g. 0x00 and 0x20 both space, 0x03/0x8F っ)
    if ch not in STR_TO_STORY_BYTE:
        STORY_BYTE_TO_STR[sb] = ch
        STR_TO_STORY_BYTE[ch] = sb


def decode_story_bytes(raw: bytes) -> str:
    """Lossless decode of +0x20 story bytes into human-readable tagged string."""
    out = []
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if b == 0xFF and i + 1 < n:
            code = raw[i + 1]
            if code in CTRL_MAP:
                out.append("{" + CTRL_MAP[code] + "}")
            else:
                out.append(f"{{FF:{code:02X}}}")
            i += 2
        elif b in STORY_BYTE_TO_STR:
            ch = STORY_BYTE_TO_STR[b]
            if ch in "{}\\":
                out.append(f"{{RAW:{b:02X}}}")
            else:
                out.append(ch)
            i += 1
        else:
            out.append(f"{{RAW:{b:02X}}}")
            i += 1
    return "".join(out)


TAG_RE = re.compile(r"\{([A-Z0-9_:]+)\}")


def encode_story_text(text: str) -> bytes:
    """Encode tagged story string back to +0x20 story bytes (exact inverse of decode_story_bytes)."""
    out = bytearray()
    pos = 0
    n = len(text)
    while pos < n:
        if text[pos] == "{":
            m = TAG_RE.match(text, pos)
            if not m:
                raise ValueError(f"Malformed tag at pos {pos}: {text[pos:pos+16]!r}")
            tag = m.group(1)
            if tag in REV_CTRL_MAP:
                out.append(0xFF)
                out.append(REV_CTRL_MAP[tag])
            elif tag.startswith("FF:"):
                out.append(0xFF)
                out.append(int(tag[3:], 16))
            elif tag.startswith("RAW:"):
                out.append(int(tag[4:], 16))
            else:
                raise ValueError(f"Unknown tag: {{{tag}}}")
            pos = m.end()
        else:
            ch = text[pos]
            if ch not in STR_TO_STORY_BYTE:
                raise ValueError(f"Unsupported story char {ch!r} at pos {pos}")
            out.append(STR_TO_STORY_BYTE[ch])
            pos += 1
    return bytes(out)


def dump_story(rom: bytes):
    blocks = []
    total_dialogues = 0
    total_raw = 0

    bank_specs = [(0x0E, 18), (0x0F, 16)]
    for bank, count in bank_specs:
        boff = bank * 0x8000
        for idx in range(count):
            rel = struct.unpack_from("<H", rom, boff + idx * 2)[0]
            comp_off = boff + rel
            raw, end_off = gdleen_lzss.decompress_block(rom, comp_off)
            tagged = decode_story_bytes(raw)
            # Lossless roundtrip check!
            re_raw = encode_story_text(tagged)
            assert re_raw == raw, f"Story roundtrip mismatch in ${bank:02X}[{idx}]!"

            # Split into individual dialogues on {END} for easy translation
            parts = tagged.split("{END}")
            dialogues = []
            for d_idx, part in enumerate(parts):
                has_end = d_idx < len(parts) - 1
                if not part and not has_end:
                    continue
                dialogues.append({
                    "id": f"B{bank:02X}_{idx:02d}_{d_idx:03d}",
                    "jp": part + ("{END}" if has_end else ""),
                    "en": "",
                })
            total_dialogues += len(dialogues)
            total_raw += len(raw)
            blocks.append({
                "bank": f"${bank:02X}",
                "block_index": idx,
                "rom_offset": f"0x{comp_off:05X}",
                "comp_size": end_off - comp_off,
                "raw_size": len(raw),
                "dialogue_count": len(dialogues),
                "dialogues": dialogues,
            })

    OUT_STORY.parent.mkdir(parents=True, exist_ok=True)
    OUT_STORY.write_text(
        json.dumps(
            {
                "format": "gdleen_lzss_story_v1",
                "total_blocks": len(blocks),
                "total_dialogues": total_dialogues,
                "total_raw_bytes": total_raw,
                "blocks": blocks,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Story dump OK: {len(blocks)} blocks, {total_dialogues} dialogues, {total_raw} raw bytes -> {OUT_STORY.name}")


def extract_fixed_dakuten_table(rom: bytes, start: int, end: int, stride: int = 16, text_len: int = 8):
    """Extract fixed-width table entries: [dakuten row (8B)][text row (8B)]."""
    entries = []
    idx = 0
    for off in range(start, end, stride):
        dak = rom[off : off + text_len]
        txt = rom[off + text_len : off + stride]
        dec_dak = gdleen_tbl.decode_bytes(dak)
        dec_txt = gdleen_tbl.decode_bytes(txt)
        entries.append({
            "index": idx,
            "dakuten_offset": f"0x{off:05X}",
            "text_offset": f"0x{off + text_len:05X}",
            "max_len": text_len,
            "jp_dakuten": dec_dak,
            "jp": dec_txt,
            "en": "",
        })
        idx += 1
    return entries


def extract_ff_strings(rom: bytes, start: int, end: int):
    """Extract FF-terminated strings (handling FE xx xx cursor jumps) in a Bank $09/$0A region."""
    entries = []
    p = start
    while p < end:
        # Skip control/padding bytes
        if rom[p] in (0xFF, 0x00):
            p += 1
            continue
        if rom[p] == 0xFE and p + 2 < end:
            p += 3
            continue
        s = p
        while p < end and rom[p] not in (0xFF, 0xFE):
            p += 1
        chunk = rom[s:p]
        if len(chunk) >= 2 and all(b in gdleen_tbl.BYTE_TO_CHAR for b in chunk):
            txt = gdleen_tbl.decode_bytes(chunk)
            # Filter out pure spaces or pure dakuten lines
            if txt.strip(" ゛゜"):
                entries.append({
                    "offset": f"0x{s:05X}",
                    "max_len": len(chunk),
                    "jp": txt,
                    "en": "",
                })
    return entries


def dump_tables(rom: bytes):
    # Locate exact start of Party/Enemy fixed-16B table:
    # 0x488D7 = リュウ (78 4D 53), 0x488E7 = トラン/ドラン (64 77 7D) -> stride = 16 (8B dakuten + 8B text)
    pos_ryu = rom.find(bytes([0x78, 0x4D, 0x53]), 0x488C0, 0x48920)
    pos_doran = rom.find(bytes([0xCB, 0x77, 0x7D]), 0x488C0, 0x48920)
    assert pos_ryu != -1 and pos_doran > pos_ryu, f"Failed to locate party table ({pos_ryu}, {pos_doran})"
    enemy_stride = pos_doran - pos_ryu
    enemy_text_len = enemy_stride // 2
    enemy_start = pos_ryu - enemy_text_len

    enemy_end = enemy_start
    while enemy_end + enemy_stride <= 0x491D0:
        seg = rom[enemy_end + enemy_text_len : enemy_end + enemy_stride]
        if seg.count(0x01) >= 2:  # "!!" marker after table
            break
        enemy_end += enemy_stride

    # Item/Weapon/Armor/Spell table: エッタの (54 4F 60 A9) & とくけし (A4 98 99 9C)
    pos_etta = rom.find(bytes([0x54, 0x4F, 0x60, 0xA9]), 0x49B00, 0x49C40)
    pos_doku = rom.find(bytes([0xA4, 0x98, 0x99, 0x9C]), 0x49B00, 0x49C40)
    assert pos_etta != -1 and pos_doku > pos_etta, f"Failed to locate item table ({pos_etta}, {pos_doku})"
    item_stride = pos_doku - pos_etta
    item_text_len = item_stride // 2
    item_start = pos_etta - item_text_len
    while item_start - item_stride >= 0x49A80:
        prev = rom[item_start - item_text_len : item_start]
        if not all(b in gdleen_tbl.BYTE_TO_CHAR for b in prev) or not gdleen_tbl.decode_bytes(prev).strip(" ゛゜"):
            break
        item_start -= item_stride
    item_end = pos_etta - item_text_len
    while item_end + item_stride <= 0x4A880:
        cur = rom[item_end + item_text_len : item_end + item_stride]
        if not all(b in gdleen_tbl.BYTE_TO_CHAR for b in cur) or not gdleen_tbl.decode_bytes(cur).strip(" ゛゜"):
            break
        item_end += item_stride

    # Spells & Ailments table right after items/gear (starts around 0x4A4EF..0x4A830, stride 16)
    pos_mezame = rom.find(bytes([0xB2, 0x9B, 0xB2]), 0x4A500, 0x4A600)  # めさめ (めざめ)
    pos_ayashi = rom.find(bytes([0x91, 0xB4, 0x9C, 0xAB]), 0x4A500, 0x4A600)  # あやしひ
    spell_stride = pos_ayashi - pos_mezame
    spell_text_len = spell_stride // 2
    spell_start = pos_mezame - spell_text_len
    while spell_start - spell_stride >= 0x4A4CF:
        prev = rom[spell_start - spell_text_len : spell_start]
        if not all(b in gdleen_tbl.BYTE_TO_CHAR for b in prev) or not gdleen_tbl.decode_bytes(prev).strip(" ゛゜"):
            break
        spell_start -= spell_stride
    spell_end = pos_mezame - spell_text_len
    while spell_end + spell_stride <= 0x4A880:
        cur = rom[spell_end + spell_text_len : spell_end + spell_stride]
        if not all(b in gdleen_tbl.BYTE_TO_CHAR for b in cur) or not gdleen_tbl.decode_bytes(cur).strip(" ゛゜"):
            break
        spell_end += spell_stride

    enemies = extract_fixed_dakuten_table(rom, enemy_start, enemy_end, enemy_stride, enemy_text_len)
    items_gear = extract_fixed_dakuten_table(rom, item_start, item_end, item_stride, item_text_len)
    spells_ailments = extract_fixed_dakuten_table(rom, spell_start, spell_end, spell_stride, spell_text_len)
    locations = extract_ff_strings(rom, 0x4BF4B, 0x4C538)
    field_msgs = extract_ff_strings(rom, 0x531D0, 0x536B7)

    data = {
        "format": "gdleen_tables_v1",
        "summary": {
            "party_and_enemies": {"count": len(enemies), "stride": enemy_stride, "text_len": enemy_text_len, "range": f"0x{enemy_start:05X}-0x{enemy_end:05X}"},
            "items_and_gear": {"count": len(items_gear), "stride": item_stride, "text_len": item_text_len, "range": f"0x{item_start:05X}-0x{item_end:05X}"},
            "spells_and_ailments": {"count": len(spells_ailments), "stride": spell_stride, "text_len": spell_text_len, "range": f"0x{spell_start:05X}-0x{spell_end:05X}"},
            "locations": {"count": len(locations), "range": "0x4BF4B-0x4C538"},
            "field_messages": {"count": len(field_msgs), "range": "0x531D0-0x536B7"},
        },
        "party_and_enemies": enemies,
        "items_and_gear": items_gear,
        "spells_and_ailments": spells_ailments,
        "locations": locations,
        "field_messages": field_msgs,
    }
    OUT_TABLES.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Tables dump OK -> {OUT_TABLES.name}:")
    for k, v in data["summary"].items():
        print(f"  - {k}: {v}")


if __name__ == "__main__":
    rom_bytes = ORIG_ROM.read_bytes()
    dump_story(rom_bytes)
    dump_tables(rom_bytes)
