#!/usr/bin/env python3
"""Deterministic Linter & LZSS Story Reinserter for Gdleen (SNES).

Reads translated dialogues from JSON (id -> en text), validates line lengths,
character set, and control tags, encodes with +0x20 story offset (supporting
injected lowercase a-z + '), recompresses modified LZSS blocks, and repacks
Bank $0E / $0F with updated 16-bit relative pointer tables.
"""

import json
import re
import struct
from pathlib import Path

import gdleen_lzss
import gdleen_tbl
from dump_script import CTRL_MAP, REV_CTRL_MAP, encode_story_text

ROOT = Path(__file__).resolve().parent.parent
STORY_JP = ROOT / "script" / "story_jp.json"
MAX_LINE_WIDTH = 26

TAG_RE = re.compile(r"\{([A-Z0-9_:]+)\}")

# Story byte map for English mixed-case (+0x20 offset)
EN_STORY_BYTE = {}
for ch, b in gdleen_tbl.EN_CHAR_TO_BYTE.items():
    sb = (b + 0x20) & 0xFF
    if sb != 0xFF:
        EN_STORY_BYTE[ch] = sb


def lint_dialogue(dlg_id: str, text: str) -> list[str]:
    """Check line width (<= 26 visible chars), valid tags, supported ASCII chars,
    and Gdleen's mandatory paired-row (Dakuten+Text) parity rule:
    Every {WAIT} MUST occur on a text row (odd number of {NL} since start / previous {WAIT} / {FF:FC}).
    """
    errors = []
    # 1. Check line widths
    segments = re.split(r"\{(?:NL|WAIT|END|FF:FC)\}", text)
    for line_idx, seg in enumerate(segments):
        visible = TAG_RE.sub("", seg)
        if len(visible) > MAX_LINE_WIDTH:
            errors.append(
                f"{dlg_id} line {line_idx}: {len(visible)} chars > {MAX_LINE_WIDTH}: {visible!r}"
            )
    # 2. Check Gdleen's exact 8-row (4 Dakuten+Text pair) page rule before every {WAIT}:
    #    - {FF:FC} is an inline wait+newline (moves from text row to next dakuten row) and must NEVER be preceded by {NL}.
    #    - Every {WAIT} page must have exact total (NL + FF:FC) == 7 (4 visible lines max, padded to full 8-row box).
    if "{WAIT}" in text:
        pages = text.split("{WAIT}")[:-1]
        for p_idx, page in enumerate(pages):
            if "{NL}{FF:FC}" in page:
                errors.append(
                    f"{dlg_id} page {p_idx}: {{NL}} immediately before {{FF:FC}}! "
                    "{FF:FC} already advances 1 row into the dakuten row."
                )
            nl_count = page.count("{NL}")
            fc_count = page.count("{FF:FC}")
            if nl_count + fc_count != 7:
                errors.append(
                    f"{dlg_id} page {p_idx}: NL({nl_count}) + FF:FC({fc_count}) = {nl_count + fc_count} != 7 before {{WAIT}}! "
                    "Gdleen requires exact 8-row (NL + FF:FC == 7) pages."
                )
    # 3. Validate all tags and characters
    pos = 0
    while pos < len(text):
        if text[pos] == "{":
            m = TAG_RE.match(text, pos)
            if not m:
                errors.append(f"{dlg_id}: malformed tag at pos {pos}: {text[pos:pos+16]!r}")
                break
            tag = m.group(1)
            if tag not in REV_CTRL_MAP and not tag.startswith(("FF:", "RAW:")):
                errors.append(f"{dlg_id}: unknown tag {{{tag}}}")
            pos = m.end()
        else:
            ch = text[pos]
            if ch not in EN_STORY_BYTE:
                errors.append(f"{dlg_id}: unsupported char {ch!r} at pos {pos}")
            pos += 1
    return errors


def encode_en_story(text: str) -> bytes:
    """Encode English mixed-case tagged story string into +0x20 story bytes."""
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
            elif tag.startswith("RAW:"):
                out.append(int(tag[4:], 16))
            else:
                raise ValueError(f"Unknown tag: {{{tag}}}")
            pos = m.end()
        else:
            ch = text[pos]
            if ch not in EN_STORY_BYTE:
                raise ValueError(f"Unsupported EN story char: {ch!r}")
            out.append(EN_STORY_BYTE[ch])
            pos += 1
    return bytes(out)


def apply_story_translations(rom: bytearray, translation_files: list[Path]) -> dict:
    """Apply all non-empty translations from `translation_files` into Bank $0E/$0F.
    Each file can be either {id: en_text} dict or full story_jp.json-style structure.
    """
    translations: dict[str, str] = {}
    for tf in translation_files:
        if not tf.exists():
            continue
        data = json.loads(tf.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "blocks" in data:
            for b in data["blocks"]:
                for d in b["dialogues"]:
                    if d.get("en"):
                        translations[d["id"]] = d["en"]
        elif isinstance(data, dict):
            for k, v in data.items():
                if v:
                    translations[k] = v

    if not translations:
        return {"translated_dialogues": 0, "modified_banks": []}

    # Lint every translated dialogue before touching the ROM!
    all_errors = []
    for dlg_id, en_text in translations.items():
        all_errors.extend(lint_dialogue(dlg_id, en_text))
    if all_errors:
        raise ValueError("Story lint failed:\n  " + "\n  ".join(all_errors[:20]))

    base_story = json.loads(STORY_JP.read_text(encoding="utf-8"))

    # Expand ROM to 2 MB LoROM ($00-$3F) if not already 2 MB, so modified story blocks
    # go cleanly into fresh banks $20+ via the engine's native LZSS resource tables:
    #   $00:E674 (0x06674) = Bank number per ResID (176 entries)
    #   $00:E724 (0x06724) = Block index per ResID (176 entries)
    if len(rom) < 0x200000:
        rom.extend(b"\xFF" * (0x200000 - len(rom)))
        rom[0x7FD7] = 0x0B  # SNES LoROM header: 2 MB (16 Mbit)

    # Map (orig_bank, orig_block_idx) -> list of ResIDs referencing it (handles aliases like 0xA3..0xA5!)
    # Also keep reverse map orig_rid -> (orig_bank, orig_block_idx) for Bank $04 WRAM pointer updates!
    res_map: dict[tuple[int, int], list[int]] = {}
    rid_to_orig_blk: dict[int, tuple[int, int]] = {}
    for rid in range(176):
        bk = rom[0x6674 + rid]
        bi = rom[0x6724 + rid]
        res_map.setdefault((bk, bi), []).append(rid)
        rid_to_orig_blk[rid] = (bk, bi)

    # Track exact dialogue byte-offset mapping per (orig_bank, orig_idx): old_off -> new_off
    blk_offset_map: dict[tuple[int, int], dict[int, int]] = {}

    # Pack all modified story blocks into fresh banks starting at $20
    cur_bank = 0x20
    bank_chunks: list[tuple[list[int], bytes]] = []  # (rids, compressed_bytes)
    modified_banks = []

    def flush_bank(bank_num: int, chunks: list[tuple[list[int], bytes]]):
        if not chunks:
            return
        boff = bank_num * 0x8000
        hdr_size = len(chunks) * 2
        pos = hdr_size
        for new_idx, (rids, cb) in enumerate(chunks):
            struct.pack_into("<H", rom, boff + new_idx * 2, pos)
            rom[boff + pos : boff + pos + len(cb)] = cb
            pos += len(cb)
            for rid in rids:
                rom[0x6674 + rid] = bank_num
                rom[0x6724 + rid] = new_idx
        modified_banks.append((f"${bank_num:02X}", len(chunks), pos, 0x8000 - pos))

    for b in base_story["blocks"]:
        if not any(d["id"] in translations for d in b["dialogues"]):
            continue
        orig_bank = int(b["bank"].lstrip("$"), 16)
        orig_idx = b["block_index"]
        rids = res_map.get((orig_bank, orig_idx), [])
        assert rids, f"No ResID found for ${orig_bank:02X}[{orig_idx}]"

        raw_out = bytearray()
        old_pos = 0
        off_map: dict[int, int] = {}
        for d in b["dialogues"]:
            orig_bytes = encode_story_text(d["jp"])
            off_map[old_pos] = len(raw_out)
            old_pos += len(orig_bytes)
            if d["id"] in translations:
                raw_out += encode_en_story(translations[d["id"]])
            else:
                raw_out += orig_bytes
        blk_offset_map[(orig_bank, orig_idx)] = off_map

        new_comp = gdleen_lzss.compress_block(bytes(raw_out))
        check_raw, _ = gdleen_lzss.decompress_block(new_comp, 0)
        assert check_raw == bytes(raw_out), f"LZSS roundtrip failed for ${orig_bank:02X}[{orig_idx}]"

        # Check if adding this block fits in cur_bank (header + data <= 32768)
        projected = (len(bank_chunks) + 1) * 2 + sum(len(c) for _, c in bank_chunks) + len(new_comp)
        if projected > 0x8000:
            flush_bank(cur_bank, bank_chunks)
            cur_bank += 1
            bank_chunks = []
        bank_chunks.append((rids, new_comp))

    flush_bank(cur_bank, bank_chunks)

    # CRITICAL: Update Bank $04's two native 24-bit WRAM dialogue pointer tables ($7E:7000 base)!
    #   Table 1 (NPC dialogues):   188 entries, ptrs at 0x20661 ($04:8661), ResIDs at 0x20CF1 ($04:8CF1)
    #   Table 2 (Story events):    372 entries, ptrs at 0x20895 ($04:8895), ResIDs at 0x20DAD ($04:8DAD)
    WRAM_BASE = 0x7000
    updated_ptrs = 0
    for ptr_base, rid_base, count in [(0x20661, 0x20CF1, 188), (0x20895, 0x20DAD, 372)]:
        for i in range(count):
            rid = rom[rid_base + i]
            orig_blk = rid_to_orig_blk.get(rid)
            if orig_blk not in blk_offset_map:
                continue
            p_off = ptr_base + i * 3
            old_addr = rom[p_off] | (rom[p_off + 1] << 8)
            wram_bank = rom[p_off + 2]
            assert wram_bank == 0x7E and old_addr >= WRAM_BASE, (
                f"Unexpected story ptr at {p_off:#X}: ${wram_bank:02X}:{old_addr:04X}"
            )
            old_rel = old_addr - WRAM_BASE
            if old_rel not in blk_offset_map[orig_blk]:
                raise ValueError(
                    f"Story ptr mismatch for table @{ptr_base:#X}[{i}] (rid={rid}, blk={orig_blk}): "
                    f"old_rel={old_rel:#X} not in dialogue start offsets!"
                )
            new_addr = WRAM_BASE + blk_offset_map[orig_blk][old_rel]
            rom[p_off] = new_addr & 0xFF
            rom[p_off + 1] = (new_addr >> 8) & 0xFF
            updated_ptrs += 1

    return {
        "translated_dialogues": len(translations),
        "updated_wram_ptrs": updated_ptrs,
        "expanded_banks": modified_banks,
    }
