# Gdleen (SNES) – English Fan Translation v1.0 (Technical & Localization Documentation)

> **Complete End-to-End Technical & Localization Documentation**  
> *Game:* **Gdleen** (ガデュリン) — SETA, 1991 (Super Famicom; based on Ramon Yuto's 1989–1991 sci-fi/fantasy novels)  
> *Patch Version:* **v1.0** (`build/gdleen_en_v1.0.bps`)  
> *Target Tone:* Uncensored early-1990s console JRPG English in the spirit of 1991 Japanese Bubble-Era Sci-Fi/Fantasy OVAs (authentic character voices, dry humor, mild profanity for rough soldiers, intact religious/mythological terminology — zero 1992 Nintendo-of-America censorship).

---

## 1. Target ROM & Patching Instructions

- **Required Base ROM (No-Intro, unheadered, 1 MB LoROM):**
  - Filename: `Gdleen (Japan) (Rev 1).sfc`
  - Size: `1,048,576` bytes (1 MB)
  - SHA-256: `afa48d210235363e709736e8aa03d685477ad433a97bc0f72a3eb197dc075721`
- **Patch File:** `build/gdleen_en_v1.0.bps` (standard `.bps` format with CRC32 source/target/patch verification)
- **Output ROM:** `build/gdleen_en_v1.0.sfc` (`2,097,152` bytes — cleanly expanded to 2 MB LoROM with recalculated SNES internal checksum)
- **How to Apply:** Use **Flips (Floating IPS)**, **beat**, or **RomPatcher.js** to apply `gdleen_en_v1.0.bps` to the clean Japanese `Rev 1` ROM. Verified on **bsnes_mercury_accuracy** (Libretro).

---

## 2. What Is Translated in v1.0

| Component | Coverage | Storage / Method |
|---|---|---|
| **Opening Intro Cutscene Graphics** | **100%** (Cockpit alert + 4-screen post-crash scroll) | 4bpp tiles + tilemaps repacked into expanded Bank `$22` (`res_id 154, 155, 157, 158`) |
| **Main Story Script** | **100%** (all **34 LZSS blocks / 564 dialogues**) | LZSS-recompressed & packed into expanded Banks `$20`–`$21` (zero ASM hacks!) |
| **Game Data Tables** | **100%** (**506 / 507** non-empty entries: Party/Enemies, Items/Gear, Spells/Ailments, Locations, Field Messages) | In-place Banks `$09`/`$0A` with automated dakuten-row clearing (`412` bytes cleared) |
| **Battle Script, Enemy Names & Special Attacks** | **100%** (**291** 24-bit pointers / **271** unique battle messages + **107** battle actor/enemy names + **27** monster special attacks) | Dakuten-compacted & repacked via native 24-bit pointer tables in Banks `$03` (`8,673 B` used / `1,467 B` free) & `$0A` (`811 B` used / `18 B` free) |
| **System Dialogues (Inns, Shops, Vaults, Medics & Temples)** | **100%** (**119** system dialogues, `ResID 162`) | LZSS-repacked into expanded Bank `$23` (`2,373 B` comp, `30,393 B` free) + 119/119 24-bit WRAM pointers updated (`0x1EEDD`–`0x1F042`) |
| **UI, Menus, Shops, STAT, Tactics, Sub-Tabs & HUD** | **100%** (**238 in-place strings** + **50** Bank `$0A` `+0x20` STAT/Victory/Config strings + **9** Bank `$0C` 2-byte tilemap labels `TOOL`/`KEY`/`BTL`/`WPN`/`ARM`/`SHD`/`HLM`/`MAG` + `FR99` slot counter + `STAM` HUD tiles + `RDAFLMUT` Equip initials) | Banks `$05`, `$09`, `$0A`, `$0C`, `$15` |
| **Custom 8×8 Lowercase Font** | Full `a–z` + `'` + half-width `STAM` HUD tiles | Bank `$15` Block 0 (`0x60`–`0x7A`, `0xCE`–`0xCF`), compresses smaller than original (`9,960 B → 9,931 B`) |

---

## 3. End-to-End Engineering & Localization Chronicle

### Phase 1 — Headless Verification Harness (`tools/emu_runner.py`)
- Built a deterministic Python + `ctypes` Libretro runner driving `bsnes_mercury_accuracy_libretro.so`.
- Supports frame-accurate joypad scripting, savestate save/load, live WRAM/VRAM dumping, and compact PNG contact-sheet generation for rapid visual QA without manual emulator clicking.

### Phase 2 — Font Reverse Engineering & Custom Lowercase Injection (`tools/gdleen_tbl.py`, `tools/font_patch.py`)
- Extracted the 8×8 2bpp game font from live VRAM `0x8000` and traced it to **Bank `$15` Block 0** (decompressed offset `0x2200`). Each 16-byte tile uses even bytes = `0xFF` (background plane) and odd bytes = 1bpp glyph bitmap.
- Designed a retro SNES 8×8 lowercase alphabet (`a–z` + `'`) matching the original uppercase weight and baseline, injected into unused Katakana slots `0x60`–`0x7A`. Because story text applies a `+0x20` byte offset (`0x80`–`0x9A`), this placement is 100% collision-free with `0xFF` control codes and window-border tiles (`0xC0`–`0xC7`).
- Replaced the 2 half-width Katakana HUD tiles `スタ` (`0xCE`) + `ミナ` (`0xCF`) with `ST` + `AM` (`STAM`) so the party status box renders `STAM: 80` cleanly in both overworld and battle.

### Phase 3 — Custom LZSS Compression & Zero-ASM 2 MB LoROM Expansion (`tools/gdleen_lzss.py`, `tools/dump_script.py`, `tools/reinsert_story.py`)
- Reverse-engineered Gdleen's custom LZSS format (2-byte little-endian uncompressed size header, MSB-first flag bytes, 12-bit distance + 4-bit length backreferences) and verified **3,578 / 3,578 bytes** exact match against live WRAM.
- Implemented a lazy-matching Python LZSS compressor that consistently achieves better compression than SETA's 1991 encoder.
- Extracted all **34 compressed story blocks** from Bank `$0E` (blocks 0–17) and Bank `$0F` (blocks 0–15) — totaling **564 dialogues (104,639 raw bytes)** — with 100% lossless roundtrip verification.
- Disassembled the central LZSS resource loader (`$00:E5BC`) and discovered its native 176-entry lookup tables at **`$00:E674`** (bank table) and **`$00:E724`** (block index table), including 3 aliased story entries (`0xA3`–`0xA5`), as well as Bank `$04`'s two native 24-bit WRAM dialogue pointer tables (`$04:8661` / `$04:8CF1` for 188 NPC dialogues and `$04:8895` / `$04:8DAD` for 372 story events, `$7E:7000` base). Expanding the ROM from 1 MB to 2 MB and updating these native tables allows storing the entire English story in fresh Banks **`$20`** (18 blocks, 32,053 B) and **`$21`** (16 blocks, 22,650 B) with **zero 65816 ASM hooks**.

### Phase 4 — Dialogue Engine State Machine & Deterministic Linter (`tools/reinsert_story.py`)
- Disassembled the overworld dialogue engine (`$04:8000` / `$04:817D`) and uncovered its exact 8-row paired **Dakuten + Text row state machine**: every visible line occupies the text row of a pair, `{FF:FC}` acts as an inline wait+newline (never preceded by `{NL}`), and every `{WAIT}` page must contain **exact `NL + FF:FC == 7`** (up to 4 visible lines padded to the full 8-row window).
- Built a deterministic Python linter (`lint_dialogue()`) enforcing ≤26 visible characters/line, allowed ASCII character set (no `;`), exact `NL + FF:FC == 7` pagination, automatic Bank `$04` 24-bit WRAM pointer updates (560/560 pointers), and exact preservation of all control/color tags across all 564 dialogues.

### Phase 5 — Uncompressed Data Tables & UI/Menu Patching (`tools/reinsert_tables.py`, `tools/build_patch.py`)
- Extracted all **507 structured entries** across 5 tables in Banks `$09` and `$0A`: Party/Enemies (112), Items/Gear (150), Spells/Ailments (57), Locations (119), and Field Messages (69).
- Discovered that `locations` and `field_messages` use `FF`-delimited `<dakuten> FF <text> FF` pairs; `tools/reinsert_tables.py` automatically validates `max_len` and clears **412 stray Japanese dakuten bytes** across both 16-byte fixed-width tables and `FF`-delimited tables.
- Patched **225 uncompressed UI/Menu/Shop/Inn/Vault/Tactics/HUD strings** across Banks `$05`, `$09`, `$0A`, and `$0C` (Start Menu, Save/Copy/Erase, Config, Temple, Ingame Command Menu, Item Category Headers, Shop/Vault/Inn headers, Battle Tactics & Persuade menus, `FR99` remaining-slots code immediates at `0x4B29C`/`0x4B2A3`, all 8 Party HUD names, Equip single-letter party initials `RDAFLMUT`, and Battle Commands), plus **9** Bank `$0C` 2-byte tilemap sub-window headers (`TOOL`, `KEY`, `BTL`, `WPN`, `ARM`, `SHD`, `HLM`, `MAG`).
- Discovered the native **24-bit pointer tables** for the complete battle engine:
  - **Bank `$03` (`0x1C3D5`–`0x1C73E`, 291 pointers → 271 unique battle messages):** Stripped Japanese dakuten rows and repacked all 271 full-length English combat messages directly within Bank `$03` (`0x1C73E`–`0x1EEDA`: `8,674 B` used, `1,466 B` free) with zero ASM hooks and strict odd `{NL}` / ≤26-char linting.
  - **Bank `$0A` (`0x56C01`–`0x56D42`, 107 pointers → Battle actor/enemy names):** Deduplicated and repacked all 107 mixed-case English battle names cleanly within `0x56D42`–`0x5707F` (`811 B` used, `18 B` free), plus all **27** enemy special attack names (`0x5707F`–`0x5718D`) with dakuten-row clearing.

### Phase 6 — Literary Translation & Multi-Editor Voice Polish (`docs/STYLE_GUIDE.md`, `docs/GLOSSARY.md`)
- Established a shared `STYLE_GUIDE.md` and `GLOSSARY.md` anchoring character voices (Ryu, Fana, Doran, Arei, Luna, Remita, Rudo, Tao Ho, Gavana, Zuul, Olk, Queen Katia) in authentic early-90s sci-fi/fantasy RPG English.
- Translated all 507 table entries and all 564 story dialogues, followed by a full side-by-side literary & fidelity polish pass against `script/story_jp.json` that caught and fixed subtle omissions, control-code mismatches, and stiff literalisms.
- Final automated audit: **564 / 564 dialogues**, **0 lint errors**, **0 `{FF:XX}` control-code mismatches**, **0 fidelity flags**, **0 AI cliches**.

### Phase 7 — Opening Cutscene 4bpp Graphics & Live Emulator QA (`tools/intro_patch.py`)
- Located the pre-rendered 4bpp opening cutscene assets via live VRAM inspection:
  - **Cockpit Warp-Out Alert (`res_id 157 / 158`, orig Bank `$08` blk 1–2):** Preserved all 133 portrait/cockpit tiles (`rows 0–17`), injected 4bpp ASCII glyphs (bg color 1, fg color 3) into free tile slots, and rewrote screens 0 & 2.
  - **Post-Crash Narrative Scroll (`res_id 154 / 155`, orig Bank `$0F` blk 16–17):** Preserved all starfield/planet tiles (`0x000`–`0x1BF`), injected the 4bpp ASCII scroll font into the original Japanese text slots (`0x1C0`–`0x1F0`), and rendered the English narrative at exact original scroll Y-positions.
- Packed all 4 repacked LZSS blocks cleanly into expanded Bank **`$22`** (`21,291 B` used, `11,477 B` free), leaving original Banks `$08` and `$0F` untouched.
- Performed cold-boot live emulator QA across Title/Start Menu, Opening Cockpit Cutscene, Post-Crash Scroll, Opening Pod Story, Ingame Menus (`ITEM`/`TOOL`/`GEAR`/`EQP`/`STAT`), and Random Battles in Lulua Forest.

---

## 4. Release v1.0 Checksums & Verification

- **Final Patch:** `build/gdleen_en_v1.0.bps` (`135,855` bytes)
  - SHA-256: `f9558a6f06d16274a955d287a69bf04ebb0aa97feec22c1dd8cab24811b6acf4`
- **Final Patched ROM:** `build/gdleen_en_v1.0.sfc` (`2,097,152` bytes)
  - SHA-256: `906b73753eccd818f50a6569b3a6810bcf81b1add196a429e0cc5b77f112e6e6`
- **Completeness:** 100% playable English release covering the opening 4bpp cutscene graphics, all 564 story dialogues, all 507 data table entries, all 271 unique battle log messages, all 107 battle names + 27 enemy special attacks, and all ingame/shop/inn/equip/tactics menus and HUD elements. (Only the stylized Japanese title-screen logo graphic `ガデュリン` is intentionally kept original.)

---

## 5. Toolchain Overview (`tools/`)

- `tools/build_patch.py` — Deterministic end-to-end builder (UI + Font + Tables + Story + Battle + Intro + SNES checksum + compact `TargetCopy` RLE `.bps` + CRC32 roundtrip verification)
- `tools/font_patch.py` — 8×8 2bpp lowercase font (`a–z`, `'`) + `STAM` HUD tile injector (Bank `$15`)
- `tools/intro_patch.py` — 4bpp opening cockpit & narrative scroll graphics patcher (Bank `$22`)
- `tools/reinsert_tables.py` — Validated 507-entry table patcher with dakuten clearing (Banks `$09`/`$0A`)
- `tools/reinsert_story.py` — Deterministic story linter + LZSS repacker into 2 MB expanded Banks `$20`–`$21`
- `tools/reinsert_battle.py` — Deterministic battle message linter + 24-bit pointer repacker (Bank `$03` 291 pointers / 271 messages, Bank `$0A` 107 battle names + 27 special attacks, Bank `$0C` 9 tilemap sub-tabs)
- `tools/gdleen_lzss.py` — Verified Gdleen LZSS decompressor & lazy-matching compressor
- `tools/gdleen_tbl.py` — Character encoding/decoding table (`+0x20` story & direct table modes)
- `tools/dump_script.py` — Full script & table extractor from clean Japanese ROM
- `tools/emu_runner.py` — Headless `bsnes_mercury_accuracy` Libretro verification runner
