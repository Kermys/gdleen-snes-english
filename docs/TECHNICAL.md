# Gdleen (SNES) – Technical Notes

## ROM Info
- **File:** `rom/Gdleen (Japan) (Rev 1).sfc` (No-Intro, unheadered)
- **Title:** `GDLEEN`
- **SHA-256:** `afa48d210235363e709736e8aa03d685477ad433a97bc0f72a3eb197dc075721`
- **Mapping:** LoROM (`0x20`, SlowROM, 32 banks × 32 KB: `$00:8000`–`$1F:FFFF`)
- **Size:** 1,048,576 bytes (1 MB / 8 Mbit), SRAM 8 KB (`0x03`)
- **Free Space:** ~5.8 KB trailing `0xFF` across banks → full translation can expand LoROM to 2 MB (`$20`–`$3F`) if needed.

## Compression Engine (`tools/gdleen_lzss.py`) – 100% Verified
- Used across the ROM for story dialogue banks (`$0E`, `$0F`) AND graphics/font banks (`$08`, `$10`–`$1D`).
- **Bank Header:** Every compressed bank starts at offset `0x0000` with a **16-bit LE relative pointer table** (`ptr[0]` equals the table size in bytes, e.g. `0x0024` = 18 blocks).
- **Block Format:**
  - 2-byte LE uncompressed size header (`uint16`)
  - Flag byte (**MSB-first**, bit 7 → bit 0):
    - `0`: 1 literal byte
    - `1`: 2-byte backreference `(b0, b1)`:
      - `length = (b0 & 0x0F) + 3` (3..18 bytes)
      - `dist   = (((b0 & 0xF0) << 4) | b1) + 1` (1..4096 bytes)
- Verified **3,578 / 3,578 bytes** exact match against live WRAM (`0x07000+`) for Bank `$0E` Block 14 (`0x7612F`).

## Font & Encoding (`tools/gdleen_tbl.py`)
- **ROM Location (Confirmed!):** **Bank `$15` Block 0** (`0xA8006`..`0xAA6EE`, 13,712 bytes decompressed via `gdleen_lzss.py`).
  - 8×8 2bpp font base sits at decompressed offset **`0x2200`** (256 tiles × 16 bytes = 4,096 bytes, loaded to VRAM `0x8000`).
  - Even bytes of each 2bpp tile are `0xFF` (background plane), odd bytes are the 1bpp glyph bitmap.
- **Built-in Latin:** `0x21`–`0x3A` (`A`–`Z`), `0x10`–`0x19` (`0`–`9`), punctuation `0x00`–`0x1F`.
- **Free Slots for Lowercase `a–z`:** `0xD7`–`0xEF` (25 slots) + `0xC0`–`0xC7` (8 slots) = **33 completely unused slots** (no kana overwrite needed!).

## Uncompressed UI, Menu & Table Banks (Bank `$09`, `$0A`, `$0C`)
- **Bank `$09`:**
  - `0x488CF`–`0x48FCF`: Party & Enemy Names (112 entries, 16-byte stride: 8B dakuten + 8B text)
  - `0x49B6F`–`0x4A4CF`: Items, Key Items, Weapons, Armor, Shields, Helmets (150 entries, 16-byte stride)
  - `0x4A4CF`–`0x4A830`: Spells & Status Ailments (16-byte stride)
  - `0x4BF4B`–`0x4C538`: Locations / Towns / Dungeons / Shops (119 entries, `FF`-terminated)
  - `0x4C61D`+: **24-bit Long Pointer Table** (`[lo, hi, bank]`) for all Ingame & Start Menu blocks (`$09:C6C8`–`$09:CDAA`)
- **Bank `$0A`:**
  - `0x5315C`–`0x536B7`: Save-slot `EMPTY` + 69 Field/Item action messages
  - `0x5524A`–`0x55280`, `0x56A58`–`0x56C00`: Battle commands & Status labels
- **Bank `$0C` (`0x65531`):** Field/Status HUD party names.

## Main Story Dialogue Script (Bank `$0E` & `$0F`)
- **34 LZSS blocks total:** Bank `$0E` (18 blocks, 61,789B) + Bank `$0F` (16 blocks, 42,850B) = **564 dialogues, 104,639 raw bytes** (`script/story_jp.json`).
- **Encoding:** Standard `gdleen_tbl.py` bytes shifted by **`+0x20`**.
- **Control Codes:** `FF 08` (`{GREEN}`), `FF 09` (`{RED}`), `FF 0A` (`{WHITE}`), `FF FD` (`{NL}`), `FF FE` (`{WAIT}`), `FF FF` (`{END}`).

## Intro Cutscene Architecture
- Opening spaceship crash & parachute intro (`04_intro1.state` → `05_after_intro.state`) uses dedicated deduplicated graphics tiles loaded into `VRAM 0x2000` (separate from the RPG text engine). To be patched in Etappe 7.
