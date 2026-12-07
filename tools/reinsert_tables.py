#!/usr/bin/env python3
"""Deterministic Linter & In-Place Table Reinserter for Gdleen (SNES).

Patches translated entries from script/tables_en.json back into Bank $09 / $0A:
- Fixed-width 16-byte stride tables (8B dakuten + 8B text):
    * party_and_enemies (112)
    * items_and_gear (150)
    * spells_and_ailments (57)
- FF-delimited paired (dakuten FF text FF) tables:
    * locations (119)
    * field_messages (69)

For every patched entry:
- Validates character set against gdleen_tbl.EN_CHAR_TO_BYTE (mixed-case safe)
- Validates len(encoded) <= max_len
- Pads remaining bytes with 0x00 (space)
- Clears Japanese dakuten/handakuten marks (0x7E/0x7F/0xBE/0xBF -> 0x00) in the
  associated dakuten row so no stray marks float above English text.
"""

import json
from pathlib import Path

import gdleen_tbl

ROOT = Path(__file__).resolve().parent.parent
TABLES_EN = ROOT / "script" / "tables_en.json"

FIXED_SECTIONS = ("party_and_enemies", "items_and_gear", "spells_and_ailments")
VAR_SECTIONS = ("locations", "field_messages")
DAKUTEN_BYTES = {0x7E, 0x7F, 0xBE, 0xBF}


def lint_tables(data: dict) -> list[str]:
    """Validate every non-empty English entry in tables_en.json."""
    errors: list[str] = []
    for sec in FIXED_SECTIONS + VAR_SECTIONS:
        if sec not in data:
            errors.append(f"Missing section: {sec}")
            continue
        for idx, entry in enumerate(data[sec]):
            en = entry.get("en", "")
            jp = entry.get("jp", "")
            max_len = entry["max_len"]
            if not en:
                if jp.strip():
                    errors.append(f"{sec}[{idx}]: missing 'en' for JP {jp!r}")
                continue
            if len(en) > max_len:
                errors.append(
                    f"{sec}[{idx}]: length {len(en)} > max_len {max_len}: {en!r} (JP: {jp!r})"
                )
            for ch in en:
                if ch not in gdleen_tbl.EN_CHAR_TO_BYTE:
                    errors.append(
                        f"{sec}[{idx}]: unsupported char {ch!r} in {en!r}"
                    )
    return errors


def _clear_preceding_dakuten_row(rom: bytearray, text_offset: int) -> int:
    """For FF-delimited tables (<dakuten> FF <text> FF), clear dakuten bytes
    in the slice immediately preceding the 0xFF before text_offset.
    Only touches 0x7E/0x7F/0xBE/0xBF bytes inside a valid dakuten row (all bytes
    in {0x00, 0x7E, 0x7F, 0xBE, 0xBF}).
    """
    if text_offset < 2 or rom[text_offset - 1] != 0xFF:
        return 0
    # Scan backwards to previous 0xFF (max 32 bytes safety cap)
    end = text_offset - 1
    start = end - 1
    while start >= 0 and (end - start) <= 32 and rom[start] != 0xFF:
        start -= 1
    row_start = start + 1
    row = rom[row_start:end]
    if not row:
        return 0
    # Safety check: only clear if every byte in this preceding slice is space or dakuten
    if all(b == 0x00 or b in DAKUTEN_BYTES for b in row):
        cleared = 0
        for p in range(row_start, end):
            if rom[p] in DAKUTEN_BYTES:
                rom[p] = 0x00
                cleared += 1
        return cleared
    return 0


def apply_table_translations(rom: bytearray, tables_path: Path = TABLES_EN) -> dict:
    """Lint and apply all translated entries from tables_en.json into rom."""
    if not tables_path.exists():
        return {"patched_entries": 0, "cleared_dakuten_bytes": 0, "skipped": True}

    data = json.loads(tables_path.read_text(encoding="utf-8"))
    errors = lint_tables(data)
    if errors:
        raise ValueError("Table lint failed:\n  " + "\n  ".join(errors[:30]))

    patched = 0
    cleared_dak = 0

    for sec in FIXED_SECTIONS:
        for entry in data[sec]:
            en = entry.get("en", "")
            if not en:
                continue
            dak_off = int(entry["dakuten_offset"], 16)
            txt_off = int(entry["text_offset"], 16)
            max_len = entry["max_len"]
            enc = gdleen_tbl.encode_en_mixed(en)
            assert len(enc) <= max_len
            # Clear fixed-width dakuten row (8 bytes of 0x00)
            for p in range(dak_off, dak_off + max_len):
                if rom[p] != 0x00:
                    cleared_dak += 1
                rom[p] = 0x00
            rom[txt_off : txt_off + max_len] = enc + bytes([0x00] * (max_len - len(enc)))
            patched += 1

    for sec in VAR_SECTIONS:
        for entry in data[sec]:
            en = entry.get("en", "")
            if not en:
                continue
            txt_off = int(entry["offset"], 16)
            max_len = entry["max_len"]
            enc = gdleen_tbl.encode_en_mixed(en)
            assert len(enc) <= max_len
            cleared_dak += _clear_preceding_dakuten_row(rom, txt_off)
            rom[txt_off : txt_off + max_len] = enc + bytes([0x00] * (max_len - len(enc)))
            patched += 1

    return {
        "patched_entries": patched,
        "cleared_dakuten_bytes": cleared_dak,
        "skipped": False,
    }


if __name__ == "__main__":
    if not TABLES_EN.exists():
        print(f"No {TABLES_EN} found yet.")
    else:
        data = json.loads(TABLES_EN.read_text(encoding="utf-8"))
        errs = lint_tables(data)
        if errs:
            print(f"FAIL: {len(errs)} errors:")
            for e in errs[:30]:
                print(" ", e)
            raise SystemExit(1)
        print("OK! tables_en.json passed all lint checks.")
