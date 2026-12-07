# Gdleen (SNES / Super Famicom) — English Fan Translation

> **Status:** `v1.0-rc1` (Public Beta — 100% translated, actively playtest-verified; full playthrough feedback welcome via GitHub Issues!)  
> **Game:** *Gdleen* (ガデュリン) — SETA Corporation / Jorudan, 1991 (the very first RPG released for the Super Famicom)

A complete, uncensored English fan translation and open-source **zero-ASM** build toolchain for the 1991 Super Famicom sci-fi/fantasy JRPG **Gdleen**, based on Ramon Yuto's 1989–1991 novels.

---

## Highlights & Localization Philosophy

- **Uncensored 1991 OVA Tone:** Written in the punchy, lively spirit of early-1990s Japanese sci-fi/fantasy OVAs and console RPGs — preserving character voices, ages, social status, dry humor, and mythological/religious terminology (*Gavana*, *Temple*, *Soul*, *Death*) with zero 1990s Nintendo-of-America censorship.
- **Canon & Glossary Consistency:** Built around a dedicated [`docs/STYLE_GUIDE.md`](docs/STYLE_GUIDE.md) and [`docs/GLOSSARY.md`](docs/GLOSSARY.md) aligning names, locations, items, spells, and lore across all story blocks, battle logs, and menus.
- **100% Zero-ASM Engineering:** Expands the ROM cleanly from 1 MB to 2 MB LoROM using Gdleen's native LZSS resource tables (`$00:E674`/`$00:E724`) and native 24-bit pointer tables (Banks `$03`, `$04`, `$0A`) — no 65816 engine hooks required.
- **Complete Coverage:**
  - **Opening Cutscene 4bpp Graphics:** Cockpit warp-out alert & 4-screen post-crash narrative scroll (Bank `$22`).
  - **Main Story Script:** All **564 dialogues** across 34 LZSS blocks (Banks `$20`–`$21`, all 560/560 Bank `$04` 24-bit WRAM pointers updated).
  - **System Dialogues:** All **119** Inn, Shop, Vault, Medic, and Gavana Temple dialogues (`ResID 162` → Bank `$23`, 119/119 WRAM pointers updated).
  - **Battle Engine:** All **291** Bank `$03` 24-bit pointers (**271** unique full-length battle messages), **107** Bank `$0A` battle names, and **27** enemy special attacks.
  - **Data Tables & UI:** All **507** table entries (Party/Enemies, Items/Gear, Spells/Ailments, Locations, Field Messages), custom 8×8 2bpp lowercase font (`a–z`, `'`) + half-width `STAM` HUD tiles, full `STAT`/`EQP`/`SHOP`/`INN`/`TACTICS`/Save-&-Quit menus, and `FR99` remaining-slots indicator.

---

## Localization Philosophy & Character Voices

This project is **not a literal 1:1 machine translation**. Every line was localized and edited against a dedicated [`docs/STYLE_GUIDE.md`](docs/STYLE_GUIDE.md) and [`docs/GLOSSARY.md`](docs/GLOSSARY.md) to capture *Gdleen*'s authentic late Bubble-Era Japanese sci-fi/fantasy tone (based on Ramon Yuto's 1989–1991 light novels and 1990 OVA):

- **Uncensored 1991 Console RPG Tone:** Gritty, rhythmic, compact English inspired by classic fan localizations — zero 1990s Nintendo-of-America censorship. Mild profanity stays where the Japanese speaker swears (*"Damn it!"*, *"Bastard!"*), and religious/mythological terms remain intact (*Temple*, *God*, *Gavana*, *Priest*, *Soul*, *Death*).
- **Zero Stiff AI-isms & Zero Modern Slang:** Wooden literalisms (*"Indeed"*, *"Moreover"*, *"It appears that..."*, *"Embark on a journey"*) and modern internet slang (*"bro"*, *"vibe"*, *"literally"*) are strictly banned. Natural English pacing replaces literal Japanese fillers.
- **Distinct Character Voices:**
  - **Ryu** *(Earth corporate spacefarer, late 20s):* Grounded, pragmatic, dryly sarcastic — talks like a regular guy dropped into an alien world, not a medieval knight.
  - **Fana** *(Young Euradonian woman):* Warm, sincere, gentle yet brave, with clear emotional honesty.
  - **Doran** *(Bavaris warrior):* Proud, honorable, clipped military cadence.
  - **Tao Ho** *(Elderly master mage):* Gruff, eccentric, wise mentor with crisp old-fashioned phrasing.
  - **Remita** *(Young girl):* Lively, affectionate, earnest.
  - **Gavana** *(Deity / Ancient AI of Gdleen):* Calm, majestic, timeless, measured without purple prose.
  - **Zuul** *(Main antagonist):* Cold, arrogant, cutting and terse.
  - **Soldiers & Locals:** Blunt, impatient grunts vs. folksy, casual villagers and woodcutters (*"Part of me wants a look, part of me's scared stiff..."*).

---

## Screenshots

| Opening Cutscene (4bpp Graphics) | Pod Crash Cutscene | NPC Dialogue (Woodcutter Garuld) |
|---|---|---|
| ![Opening Cutscene](docs/screenshots/intro_cutscene.png) | ![Pod Cutscene](docs/screenshots/pod_cutscene.png) | ![Woodcutter Garuld](docs/screenshots/woodcutter_garuld.png) |

| Random Battle & `STAM` HUD | Equip & Item Menus |
|---|---|
| ![Battle HUD](docs/screenshots/battle_hud.png) | ![Equip Menu](docs/screenshots/equip_menu.png) |

---

## How to Apply the Patch

1. Download the latest `gdleen_en_v1.0.bps` from the **[GitHub Releases](../../releases)** page.
2. Provide your own legally obtained, unheadered Japanese **No-Intro** ROM:
   - **Filename:** `Gdleen (Japan) (Rev 1).sfc`
   - **Size:** `1,048,576` bytes (1 MB)
   - **CRC32:** `09692C77`
   - **SHA-1:** `af203cdeca2163a25411818103b7b34e966fee58`
   - **SHA-256:** `afa48d210235363e709736e8aa03d685477ad433a97bc0f72a3eb197dc075721`
3. Apply the `.bps` patch using **[Flips (Floating IPS)](https://github.com/Alcaro/Flips)**, **beat**, or **[RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/)**.
4. Play the resulting 2 MB ROM on a cycle-accurate SNES emulator (tested on **bsnes / bsnes_mercury_accuracy**).

---

## Transparency & Methodology

This project was developed using an **AI-assisted translation and reverse-engineering workflow** combined with a fully deterministic Python toolchain (custom Gdleen LZSS decompressor/compressor, strict line-width & 8-row dakuten-state-machine linter, automated pointer repacking, CRC32 BPS roundtrip verification, and headless `bsnes_mercury_accuracy` emulator checks).

If you encounter any typos, untranslated strings, or glitches during your playthrough, please open a **[GitHub Issue](../../issues)**!

For deep technical details (LZSS format, VRAM/WRAM pointer tables, 2bpp/4bpp tile layouts), see [`docs/ROMHACKING_README.md`](docs/ROMHACKING_README.md).

---

## Building from Source

Place your clean `Gdleen (Japan) (Rev 1).sfc` into `rom/` and run:

```bash
python3 tools/dump_script.py   # Extracts JP reference JSONs locally (gitignored)
python3 tools/build_patch.py   # Rebuilds patched ROM + CRC32-verified .bps
```

---

## License & Legal Notice

- **Dual License (see [`LICENSE`](LICENSE)):**
  - Build tools & scripts (`tools/`): **MIT License**
  - English translation, documentation & `.bps` patches (`script/`, `docs/`, Releases): **CC BY-NC-SA 4.0** (non-commercial — no unauthorized reproduction cartridges or paid redistribution).
- **No ROM files or copyrighted game assets are distributed in this repository.** This repository contains solely original translation scripts, documentation, and open-source patching tools, and releases only a `.bps` binary diff patch.
- **Original Publisher Status:** The original publisher, **SETA Corporation**, ceased operations and dissolved in 2009, and *Gdleen* was never officially released outside Japan. This fan translation is a strictly **non-commercial preservation and accessibility project**.
- **Rights Holder Notice:** If you are the current legal rights holder of *Gdleen* and wish for this fan translation or repository to be removed, please reach out by opening an Issue or contacting the repository owner directly, and it will be taken down promptly and without hesitation.
