#!/usr/bin/env python3
"""Repack translated Bank $03 battle messages, Bank $0A battle names/special attacks,
and Bank $0C 2-byte UI tilemaps into Gdleen (SNES).

Zero-ASM, deterministic, and strictly bounds-checked:
1. Bank $03 (0x1C3D5..0x1C73E): 291 24-bit pointers -> 271 unique battle messages
   repacked cleanly in-place within 0x1C73E..0x1EEDA (10,140 B) after stripping
   Japanese dakuten rows (saving thousands of bytes -> full English prose fits!).
2. Bank $0A (0x56C01..0x56D42): 107 24-bit pointers -> Battle actor/enemy names
   repacked cleanly in 0x56D42..0x5707F (829 B) using canonical English names.
3. Bank $0A (0x5707F..0x5718D): 27 enemy special attack names (4-char slots +
   cleared dakuten rows).
4. Bank $0C (0x62AF4..0x62B34 & 0x64EE4): 2-byte tilemap labels for Item/Equip/Magic
   sub-windows (TOOL, KEY, BTL, WPN, ARM, SHD, HLM, MAG).
"""

import json
import re
from collections import Counter
from pathlib import Path
from gdleen_tbl import encode_ascii, encode_en_mixed

ROOT = Path(__file__).resolve().parent.parent
BATTLE_JP_PATH = ROOT / "script" / "battle_msgs_jp.json"
BATTLE_EN_PATH = ROOT / "script" / "battle_msgs_en.json"
TABLES_EN_PATH = ROOT / "script" / "tables_en.json"

B03_PTR_TABLE_START = 0x1C3D5
B03_PTR_COUNT = 291
B03_DATA_START = 0x1C73E
B03_DATA_END = 0x1EEDA  # 10,140 bytes available in Bank $03

B0A_PTR_TABLE_START = 0x56C01
B0A_PTR_COUNT = 107
B0A_DATA_START = 0x56D42
B0A_DATA_END = 0x5707F  # 829 bytes available in Bank $0A

ALLOWED_CHARS = set(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 !\"'()+,-./:?&$~"
)
TAG_RE = re.compile(r"(\{NL\}|\{WAIT\}|\{PAUSE\}|\{END\}|\{FF:[0-9A-Fa-f]{2}\})")

# Canonical party & override names for Bank $0A 107-entry battle name table
B0A_NAME_OVERRIDES = {
    0: "Eririn",
    1: "Ryu",
    2: "Doran",
    3: "Arei",
    4: "Fana",
    5: "Luna",
    6: "Remita",
    7: "Rudo",
    8: "Tao Ho",
    96: "Brestra",
    97: "Brestra",
    98: "Brestra",
}

# 27 enemy special attack names in Bank $0A (0x5707F..0x5718D)
# Each entry is (dakuten_rom_off, text_rom_off, english_4char)
B0A_SPECIAL_ATTACKS = [
    (0x57080, 0x57085, "????"),   # ????
    (0x5708A, 0x5708F, "FIRE"),   # ほのう
    (0x57094, 0x57099, "SPIT"),   # だえき
    (0x5709E, 0x570A3, "????"),   # ????
    (0x570A8, 0x570AD, "BURN"),   # やけいき (scorching breath)
    (0x570B2, 0x570B7, "BEAM"),   # レーザー
    (0x570BC, 0x570C1, "GALE"),   # あらし
    (0x570C6, 0x570CB, "GUST"),   # はやて
    (0x570D0, 0x570D5, "BOOM"),   # メガンテ (self-destruct)
    (0x570DA, 0x570DF, "DART"),   # やりにげ (hit & run)
    (0x570E4, 0x570E9, "WIND"),   # かぜ
    (0x570EE, 0x570F3, "HURL"),   # なげる
    (0x570F8, 0x570FD, "WEB "),   # くもいと
    (0x57102, 0x57107, "GRAB"),   # だきつき
    (0x5710C, 0x57111, "DRAN"),   # すいとり
    (0x57116, 0x5711B, "MUG "),   # かねとり
    (0x57120, 0x57125, "STEL"),   # ものとり
    (0x5712A, 0x5712F, "RUIN"),   # はかい
    (0x57134, 0x57139, "PETR"),   # せきか
    (0x5713E, 0x57143, "MOCK"),   # わらい
    (0x57148, 0x5714D, "VENM"),   # どくえき
    (0x57152, 0x57157, "SPOR"),   # どくふん
    (0x5715C, 0x57161, "MIST"),   # みずガス
    (0x57166, 0x5716B, "MOLD"),   # カビ
    (0x57170, 0x57175, "LURE"),   # みだら
    (0x5717A, 0x5717F, "LURE"),   # みだら
    (0x57184, 0x57189, "FEIN"),   # しぬふり
]

# Bank $0C 2-byte tilemap labels (rom_off, ascii_text, attr_byte)
# 0x62AF4: こどうぐ(4) いろいろ(4) いろいろ(4) せんとう(4) [C0]ぶき[C0][C0]よろい[C0]たて[C0][C0]かぶと[C2]
B0C_TILEMAP_PATCHES = [
    (0x62AF4, "TOOL", 0x20),
    (0x62AFC, "KEY ", 0x20),
    (0x62B04, "KEY ", 0x20),
    (0x62B0C, "BTL ", 0x20),
    # Equip sub-tabs: keep [C0] borders balanced while fitting 3-char English labels
    (0x62B16, "WPN", 0x20),   # overwrites ぶき + trailing [C0] (still has [C0] before & after!)
    (0x62B1E, "ARM", 0x20),   # overwrites よろい (3 tiles)
    (0x62B26, "SHD", 0x20),   # overwrites たて + trailing [C0] (still has [C0] before & after!)
    (0x62B2E, "HLM", 0x20),   # overwrites かぶと (3 tiles)
    # Magic sub-window header at 0x64EE4 (まほう, 3 tiles)
    (0x64EE4, "MAG", 0x20),
]


def _extract_tags(text: str) -> Counter:
    tags = TAG_RE.findall(text)
    return Counter(t for t in tags if t != "{NL}")


def lint_battle_msg(rom_off: str, jp: str, en: str) -> list[str]:
    errs = []
    if not en.endswith("{END}"):
        errs.append(f"{rom_off}: missing {{END}}")
    if not en.startswith("{NL}"):
        errs.append(f"{rom_off}: must start with {{NL}}")

    jp_tags = _extract_tags(jp)
    en_tags = _extract_tags(en)
    if jp_tags != en_tags:
        errs.append(f"{rom_off}: tag mismatch JP={dict(jp_tags)} EN={dict(en_tags)}")

    # Check disallowed chars & line width
    tokens = TAG_RE.split(en)
    line_len = 0
    nl_since_page = 0
    for tok in tokens:
        if not tok:
            continue
        if tok == "{NL}":
            if line_len > 26:
                errs.append(f"{rom_off}: line overflow ({line_len} > 26)")
            line_len = 0
            nl_since_page += 1
        elif tok in ("{WAIT}", "{PAUSE}"):
            if line_len > 26:
                errs.append(f"{rom_off}: line overflow ({line_len} > 26)")
            if nl_since_page % 2 == 0:
                errs.append(f"{rom_off}: even {{NL}} count ({nl_since_page}) before {tok}")
            line_len = 0
            nl_since_page = 0
        elif tok == "{END}":
            if line_len > 26:
                errs.append(f"{rom_off}: line overflow ({line_len} > 26)")
        elif tok.startswith("{FF:"):
            code = int(tok[4:6], 16)
            line_len += 8 if code <= 0x03 else 5
        else:
            for ch in tok:
                if ch not in ALLOWED_CHARS:
                    errs.append(f"{rom_off}: disallowed char {ch!r}")
                line_len += 1
    return errs


def encode_battle_msg(text: str) -> bytes:
    out = bytearray()
    for tok in TAG_RE.split(text):
        if not tok:
            continue
        if tok == "{NL}":
            out += b"\xFF\xFD"
        elif tok == "{WAIT}":
            out += b"\xFF\xFC"
        elif tok == "{PAUSE}":
            out += b"\xFF\xFE"
        elif tok == "{END}":
            out += b"\xFF\xFF"
        elif tok.startswith("{FF:"):
            out.append(0xFF)
            out.append(int(tok[4:6], 16))
        else:
            for b in encode_en_mixed(tok):
                out.append((b + 0x20) & 0xFF)
    return bytes(out)


def apply_battle_translations(rom: bytearray) -> dict:
    """Apply Bank $03 battle messages, Bank $0A battle names/specials, and Bank $0C tilemaps."""
    # 1. Bank $03 Battle Messages (291 pointers -> 271 unique strings)
    b3_jp = json.loads(BATTLE_JP_PATH.read_text(encoding="utf-8"))
    b3_en = json.loads(BATTLE_EN_PATH.read_text(encoding="utf-8"))

    all_errs = []
    uniq_encoded: dict[str, bytes] = {}
    for entry in b3_jp:
        off = entry["rom_off"]
        if off in uniq_encoded:
            continue
        if off not in b3_en:
            all_errs.append(f"Missing translation for {off}")
            continue
        en_txt = b3_en[off]
        all_errs.extend(lint_battle_msg(off, entry["jp"], en_txt))
        uniq_encoded[off] = encode_battle_msg(en_txt)

    if all_errs:
        raise ValueError(
            f"Battle message lint failed ({len(all_errs)} errors):\n"
            + "\n".join(all_errs[:20])
        )

    # Pack unique battle messages sequentially into Bank $03 (0x1C73E..0x1EEDA)
    cursor = B03_DATA_START
    new_snes_addrs: dict[str, int] = {}
    for off, blob in uniq_encoded.items():
        if cursor + len(blob) > B03_DATA_END:
            raise ValueError(
                f"Bank $03 battle text overflow: {cursor + len(blob):#X} > {B03_DATA_END:#X}"
            )
        rom[cursor : cursor + len(blob)] = blob
        new_snes_addrs[off] = 0x8000 + (cursor - 0x18000)
        cursor += len(blob)

    # Zero/FF-fill remaining unused tail of Bank $03 battle text area
    for i in range(cursor, B03_DATA_END):
        rom[i] = 0xFF

    # Update all 291 24-bit pointers in Bank $03 (0x1C3D5..0x1C73E)
    for entry in b3_jp:
        ptr_off = int(entry["ptr_off"], 16)
        snes_addr = new_snes_addrs[entry["rom_off"]]
        rom[ptr_off] = snes_addr & 0xFF
        rom[ptr_off + 1] = (snes_addr >> 8) & 0xFF
        rom[ptr_off + 2] = 0x03

    b3_used = cursor - B03_DATA_START
    b3_free = B03_DATA_END - cursor

    # 2. Bank $0A Battle Names (107 24-bit pointers -> 0x56D42..0x5707F, deduplicated!)
    tables_en = json.loads(TABLES_EN_PATH.read_text(encoding="utf-8"))
    pe = tables_en["party_and_enemies"]

    b0a_cursor = B0A_DATA_START
    b0a_dedup: dict[str, int] = {}
    for idx in range(B0A_PTR_COUNT):
        if idx in B0A_NAME_OVERRIDES:
            name = B0A_NAME_OVERRIDES[idx]
        else:
            name = pe[idx]["en"].strip()
        if name in b0a_dedup:
            snes_addr = b0a_dedup[name]
        else:
            enc = encode_en_mixed(name)
            # Centering / indent byte (0..4, matching original battle name box width ~10)
            ctrl = max(0, min(4, (10 - len(enc)) // 2))
            rec = bytes([ctrl]) + enc + b"\xEF"
            if b0a_cursor + len(rec) > B0A_DATA_END:
                raise ValueError(
                    f"Bank $0A battle names overflow at idx {idx}: {b0a_cursor + len(rec):#X} > {B0A_DATA_END:#X}"
                )
            snes_addr = 0x8000 + (b0a_cursor - 0x50000)
            rom[b0a_cursor : b0a_cursor + len(rec)] = rec
            b0a_dedup[name] = snes_addr
            b0a_cursor += len(rec)
        ptr_off = B0A_PTR_TABLE_START + idx * 3
        rom[ptr_off] = snes_addr & 0xFF
        rom[ptr_off + 1] = (snes_addr >> 8) & 0xFF
        rom[ptr_off + 2] = 0x0A

    b0a_used = b0a_cursor - B0A_DATA_START
    b0a_free = B0A_DATA_END - b0a_cursor

    # 3. Bank $0A 27 Enemy Special Attacks (clear dakuten + patch 4-char ASCII)
    for dak_off, txt_off, en_atk in B0A_SPECIAL_ATTACKS:
        enc = encode_ascii(en_atk)
        assert len(enc) == 4, f"Special attack {en_atk!r} must be 4 chars"
        rom[dak_off : dak_off + 4] = b"\x00\x00\x00\x00"
        rom[txt_off : txt_off + 4] = enc

    # 4. Bank $0C 2-byte Tilemap UI Labels
    for off, txt, attr in B0C_TILEMAP_PATCHES:
        enc = encode_ascii(txt)
        for k, b in enumerate(enc):
            rom[off + k * 2] = b
            rom[off + k * 2 + 1] = attr

    return {
        "b03_ptrs": len(b3_jp),
        "b03_unique": len(uniq_encoded),
        "b03_used": b3_used,
        "b03_free": b3_free,
        "b0a_names": B0A_PTR_COUNT,
        "b0a_used": b0a_used,
        "b0a_free": b0a_free,
        "b0a_specials": len(B0A_SPECIAL_ATTACKS),
        "b0c_tilemaps": len(B0C_TILEMAP_PATCHES),
    }
