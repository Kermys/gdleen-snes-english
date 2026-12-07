# Gdleen (SNES) English Translation – Project Status

- **Target Language:** English (Uncensored 1991 Retro-SNES Tone)
- **Current Milestone:** **v1.0 RELEASE COMPLETE!** (Etappe 1–7 abgeschlossen)
- **Final Release Artifacts:**
  - `build/gdleen_en_v1.0.bps` (compact CRC32-verified standard `.bps` patch, 1 MB → 2 MB LoROM)
  - `build/gdleen_en_v1.0.sfc` (ready-to-play 2 MB patched ROM, verified on `bsnes_mercury_accuracy`)
  - `docs/ROMHACKING_README.md` (complete end-to-end technical & localization chronicle ready for ROMhacking.net)

## Completed Checklist
- [x] **Etappe 1–5:** Headless emulator (`emu_runner.py`), font/table discovery, UI/Menu/Battle strings, custom LZSS decompressor/compressor (100% WRAM match), full extraction (564 story dialogues + 507 table entries)
- [x] **Etappe 6 — Schritt A:** `STYLE_GUIDE.md`, `ROMHACKING_README.md`, 8×8 2bpp lowercase font (`font_patch.py`), zero-ASM 2 MB LoROM expansion (`reinsert_story.py`), compact `TargetCopy` RLE BPS builder (`build_patch.py`), PoC verified
- [x] **Etappe 6 — Schritt B + Hydrogen Literary Polish:**
  - [x] `script/tables_en.json`: All 507 entries translated & validated (`reinsert_tables.py`: 506 entries patched, 412 dakuten bytes cleared)
  - [x] `script/story_en.json`: All 564 dialogues (34 LZSS blocks) translated & Hydrogen-edited for authentic 1991 character voice & 1:1 JP fidelity (0 lint errors, 0 `{FF:XX}` mismatches, 0 AI cliches, 0 fidelity flags), packed into expanded Banks `$20`–`$21`
- [x] **Etappe 7 — Fresh-Boot QA, Opening Cutscene Graphics & v1.0 Release:**
  - [x] Step 7A: Cold-boot emulator QA across Start Menu, Pod Story, Ingame Menus, and Random Battle; fixed `STAM` HUD tiles (`font_patch.py`), `RDAFLMUT` Equip initials, all 8 Party HUD names, Item category headers (`TOOL`/`KEY`/`BTL`/`GEAR`), and core Bank `$03` battle prompts
  - [x] Step 7B: Translated & patched pre-rendered 4bpp Opening Intro Cutscene (Cockpit alert + 4-screen Post-Crash Scroll) into expanded Bank `$22` (`tools/intro_patch.py`), visually verified from cold boot (`22_step7b_intro_and_fixes.png`, `23_step7b_scroll_verified.png`)
  - [x] Step 7C: Eliminated all remaining Japanese battle & UI text remnants (`reinsert_battle.py`: 291 Bank `$03` 24-bit pointers / 271 full-length English battle messages, 107 Bank `$0A` battle names + 27 monster special attacks, 9 Bank `$0C` 2-byte tilemap sub-tabs `TOOL`/`KEY`/`BTL`/`WPN`/`ARM`/`SHD`/`HLM`/`MAG`, Shop/Inn/Vault & Battle Tactics menus, and `FR99` remaining-slots code immediates at `0x4B29C`/`0x4B2A3`); verified from cold boot (`24_final_v1_equip_battle_qa.png`, `25_final_v1_verified.png`)
  - [x] Step 7D: Fixed Bank `$04` 24-bit WRAM dialogue pointer tables (`$04:8661` / `$04:8895`, 560/560 pointers), strict `NL + FF:FC == 7` pagination, `SETA PRESENTS` `0x1C0`/`0x1C1` tile collision, Temple Save & Quit screen (`0x480D1`–`0x48179`), all **119** Inn/Shop/Vault/Medic/Temple system dialogues (`reinsert_system.py` -> Bank `$23`, `ResID 162`, 119/119 WRAM pointers), complete Bank `$0A` `STAT`/Victory/Config UI (`0x51C6D`–`0x52043`), `EQP -> WPN` right-side `STR`/`DEF`/`SPD` (`0x4C5FA+`), `TastyFod` -> `Food`, and `{FF:00} attacks!`; built & CRC32-verified final `build/gdleen_en_v1.0.bps` (`135,855 B`, SHA-256 `f9558a6f06d16274a955d287a69bf04ebb0aa97feec22c1dd8cab24811b6acf4`) + `build/gdleen_en_v1.0.sfc` (`2,097,152 B`, SHA-256 `906b73753eccd818f50a6569b3a6810bcf81b1add196a429e0cc5b77f112e6e6`)
