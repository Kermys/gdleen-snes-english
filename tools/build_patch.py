#!/usr/bin/env python3
"""Deterministic ROM patcher & BPS generator for Gdleen (SNES) English Translation.

Reads the unmodified Japanese ROM, applies verified in-place (and later expanded)
English patches, recalculates the SNES internal checksum, writes the patched ROM,
and generates a standard-compliant .bps patch file (with roundtrip CRC32 check).
"""

import struct
import zlib
from pathlib import Path
from gdleen_tbl import encode_ascii
import font_patch
import intro_patch
import reinsert_battle
import reinsert_story
import reinsert_system
import reinsert_tables

ROOT = Path(__file__).resolve().parent.parent
ORIG_ROM = ROOT / "rom" / "Gdleen (Japan) (Rev 1).sfc"
OUT_ROM = ROOT / "build" / "gdleen_en_v1.0.sfc"
OUT_BPS = ROOT / "build" / "gdleen_en_v1.0.bps"
STORY_TRANSLATION_FILES = [
    ROOT / "script" / "story_en_poc.json",
    ROOT / "script" / "story_en.json",
]


# (rom_offset, exact_original_len, english_text_or_spaces)
INPLACE_PATCHES = [
    # --- Temple Save & Quit Screen (Bank $09, 0x480CE..0x4817A) ---
    (0x480D1, 1, " "),                        # clear dakuten
    (0x480D5, 10, "GOOD WORK!"),              # おつかれさまでした。
    (0x480E2, 23, " " * 23),                  # clear dakuten
    (0x480FC, 24, "HOLD RESET WHILE TURNING"),# ゲームをおえるときは、リセットボタンをおしながら
    (0x48117, 11, " " * 11),                  # clear dakuten
    (0x48125, 14, "THE POWER OFF."),          # でんげんを きってください。
    (0x48136, 13, " " * 13),                  # clear dakuten
    (0x48146, 16, "UNTIL NEXT TIME."),        # つぎなる たびのはじまりまで……
    (0x48159, 9, " " * 9),                    # clear dakuten
    (0x48165, 21, "LEAVING PLANET GDLEEN"),   # じんこうわくせいガデュリン を はなれます。

    # --- Main Start Menu (Bank $09, 0x4CA22+) ---
    (0x4CA24, 2, "  "),               # clear dakuten above ガデュリン
    (0x4CA29, 15, "GDLEEN MENU"),     # ガデュリン スタート・メニュー
    (0x4CA3D, 11, "SELECT FILE"),     # つぼをえらんでください
    (0x4CA4D, 11, "  FILE"),          #  たましいのつぼ   (top-right when slot selected)
    (0x4CA5D, 7, "FILE"),             # たましいのつぼ (1)
    (0x4CA6B, 7, "FILE"),             # たましいのつぼ (2)
    (0x4CA79, 7, "FILE"),             # たましいのつぼ (3)
    (0x5315C, 10, "EMPTY"),           # ほかんされていません (Bank $0A)

    # --- Submenu (existing save, 0x4CA87+) ---
    (0x4CA89, 1, " "),                # clear dakuten
    (0x4CA8D, 7, "CONT."),            # たびをつづける
    (0x4CA97, 7, "COPY"),             # なかみをうつす
    (0x4CAA1, 6, "ERASE"),            # なかみをけす
    (0x4CAAA, 8, "MSG SPD"),          # かたりてをかえる
    (0x4CAB5, 8, "MEMORY"),           # きおくのせってい

    # --- Submenu (empty save, 0x4CAC0+) ---
    (0x4CAC2, 1, " "),                # clear dakuten
    (0x4CAC6, 7, "START"),            # たびをはじめる
    (0x4CAD0, 7, "COPY"),             # なかみをうつす
    (0x4CADA, 6, "ERASE"),            # なかみをけす
    (0x4CAE3, 8, "MSG SPD"),          # かたりてをかえる
    (0x4CAEE, 8, "MEMORY"),           # きおくのせってい

    # --- Copy / Erase prompts (0x4CAF9+) ---
    (0x4CAFB, 13, "COPY TO SLOT?"),   # どのつぼに うつしますか?
    (0x4CB0D, 14, "COPIED FILE"),     # たましいのつぼ の なかみを
    (0x4CB1E, 16, "TO TARGET SLOT."), # たましいのつぼ へ うつしました
    (0x4CB33, 17, "CANNOT COPY HERE!"), # たましいのつぼ には うつせません
    (0x4CB47, 15, " " * 15),          # clear dakuten
    (0x4CB59, 17, "ERASE SLOT FIRST."), # いったん なかみを けしてください
    (0x4CB6F, 14, "ERASE THIS"),      # たましいのつぼ の なかみを
    (0x4CB80, 14, "FILE? SURE?"),     # けします。 よろしいですか?
    (0x4CB93, 3, "   "),              # clear dakuten
    (0x4CB99, 11, "YES   NO"),        # どうぞ  とんでもない
    (0x4CBA9, 14, "SAVE FILE"),       # たましいのつぼ の なかみを
    (0x4CBBA, 13, "WAS ERASED."),     # あとかたもなく けしました

    # --- Message Speed Config (0x4CBCA+) ---
    (0x4CBCC, 4, "SPD"),              # かたりて
    (0x4CBD3, 9, " " * 9),            # clear dakuten
    (0x4CBDF, 9, "FIELD MSG"),        # ふだんのメッセージ
    (0x4CBEB, 9, " " * 9),            # clear dakuten
    (0x4CBF7, 9, "BTL MSG"),          # バトルのメッセージ
    (0x4CC05, 4, "MAX"),              # たいふう (fastest)
    (0x4CC0C, 2, "  "),               # clear dakuten
    (0x4CC11, 4, "FAST"),             # こがらし
    (0x4CC18, 4, "NORM"),             # はるかぜ
    (0x4CC1F, 4, "SLOW"),             # まつかぜ

    # --- Cursor Memory Config (0x4CC26+) ---
    (0x4CC28, 3, "MEM"),              # きおく
    (0x4CC2E, 8, "FIELD"),            # ふだんのコマンド
    (0x4CC39, 1, " "),                # clear dakuten
    (0x4CC3D, 8, "BATTLE"),           # バトルのコマンド
    (0x4CC4A, 8, "FIELD"),            # ふだんのコマンド
    (0x4CC55, 8, " " * 8),            # clear dakuten
    (0x4CC60, 10, "REMEMBER"),        # えいきゅうにつづける
    (0x4CC6D, 5, " " * 5),            # clear dakuten
    (0x4CC75, 10, "RESET CMD"),       # コマンドごとになおす
    (0x4CC84, 8, "BATTLE"),           # バトルのコマンド
    (0x4CC8F, 8, " " * 8),            # clear dakuten
    (0x4CC9A, 10, "REMEMBER"),        # えいきゅうにつづける
    (0x4CCA7, 4, " " * 4),            # clear dakuten
    (0x4CCAE, 9, "PER BTL"),          # バトルごとになおす
    (0x4CCBA, 4, " " * 4),            # clear dakuten
    (0x4CCC1, 9, "PER TURN"),         # ターンごとになおす

    # --- Temple / Church & Common UI Prompts (0x4CCCD+) ---
    (0x4CCCF, 8, "HEAL"),             # からだのちりょう
    (0x4CCDA, 8, "REVIVE"),           # ししゃのふっかつ
    (0x4CCE5, 8, "SAVE"),             # たましいのほかん
    (0x4CD0F, 14, " " * 14),          # clear dakuten
    (0x4CD20, 19, "CANNOT GO ON LIKE"), # このままでは たびを つづけられない。
    (0x4CD36, 4, " " * 4),            # clear dakuten
    (0x4CD3D, 14, "THIS! USE ITEM"),  # どうぐや まほうを つかうか
    (0x4CD4E, 8, " " * 8),            # clear dakuten
    (0x4CD59, 24, "OR HEAL AT THE TEMPLE!"), # しんでんに もどって ... を ちりょうしよう!
    (0x4CD76, 3, "WHO"),              # だれに
    (0x4CD7E, 3, "WHO"),              # だれの
    (0x4CD86, 3, "WHO"),              # だれを
    (0x4CD8E, 3, "WHR"),              # どこで
    (0x4CD96, 4, "WHO?"),             # だれの?
    (0x4CD9F, 3, "EQP"),              # そうび
    (0x4CDA7, 3, "RYU"),              # リュウ

    # --- Equip -> WPN right-side stat window labels (Bank $09, 0x4C5FA+) ---
    (0x4C5FA, 3, "STR"),              # つよさ
    (0x4C600, 3, "DEF"),              # まもり
    (0x4C606, 3, "SPD"),              # はやさ

    # --- Ingame Command Menu & Submenus (Bank $09, 0x4C6C8+) ---
    (0x4C6CA, 4, "MENU"),             # コマンド
    (0x4C6D1, 26, " ITEM MAG  PREP  STAT  EQP"),  # どうぐ  まほう  そなえる  ようだい  そうび
    (0x4C6F1, 3, "ITM"),              # どうぐ
    (0x4C6F7, 5, " TOOL"),            #  こどうぐ
    (0x4C6FF, 5, " KEY "),            #  いろいろ
    (0x4C707, 5, " BTL "),            #  せんとう
    (0x4C70F, 5, " GEAR"),            #  ぶそうぐ
    (0x4C71A, 4, "PREP"),             # そなえる
    (0x4C721, 7, " HEALHP"),          #  HPかいふく
    (0x4C72E, 4, "STAT"),             # ようだい
    (0x4C735, 5, "     "),            # clear dakuten
    (0x4C73D, 6, " CHAR "),           #  ひとりずつ
    (0x4C746, 2, "  "),               # clear handakuten
    (0x4C74B, 6, " PARTY"),           #  パーティー
    (0x4C757, 4, "ACT "),             # どうする
    (0x4C75E, 4, " USE"),             #  つかう
    (0x4C765, 4, " DRP"),             #  すてる
    (0x4C76F, 4, "SURE"),             # かくにん
    (0x4C776, 4, " DRP"),             #  すてる
    (0x4C77D, 4, " NO "),             #  やめる
    (0x4C787, 4, "SURE"),             # かくにん
    (0x4C78E, 4, " ONE"),             #  ひとつ
    (0x4C795, 4, " ALL"),             #  ぜんぶ
    (0x4C79C, 4, " NO "),             #  やめる
    (0x4C7A6, 4, "ACT "),             # どうする
    (0x4C7AD, 4, " MOR"),             #  もっと
    (0x4C7B4, 4, " NO "),             #  やめる
    (0x4C7BE, 6, "HEALHP"),           # HPかいふく
    (0x4C7C7, 8, " USE ITM"),         #  どうぐをつかう
    (0x4C7D2, 8, " USE MAG"),         #  まほうをつかう
    (0x4C7E0, 2, "  "),               # clear dakuten
    (0x4C7E5, 6, "SALVE×"),           # きずぐすり×
    (0x4C7F0, 2, "  "),               # clear dakuten
    (0x4C7F5, 6, "SALVE×"),           # きずぐすり×
    (0x4C7FE, 3, "   "),              # clear dakuten
    (0x4C804, 6, "TONIC×"),           # わきぢから×

    # --- Ingame Config & Aux Prompts (Bank $09, 0x4C80D+) ---
    (0x4C80F, 4, "CFG "),             # コマンド
    (0x4C816, 10, " SPD  MEM "),      #  かたりて  きおく
    (0x4C826, 4, "SPD "),             # かたりて
    (0x4C82D, 1, " "),                # clear dakuten
    (0x4C831, 10, " FIELD MSG"),      #  ふだんのメッセージ
    (0x4C83E, 10, " " * 10),          # clear dakuten
    (0x4C84B, 10, " BTL MSG  "),      #  バトルのメッセージ
    (0x4C85B, 3, "MEM"),              # きおく
    (0x4C861, 8, "FIELD   "),         # ふだんのコマンド
    (0x4C86C, 1, " "),                # clear dakuten
    (0x4C870, 8, "BATTLE  "),         # バトルのコマンド
    (0x4C87E, 12, "FIELD MSGSPD"),    # ふだんのメッセージそくど
    (0x4C88D, 1, " "),                # clear dakuten
    (0x4C891, 23, " MAX   FAST  NORM  SLOW"), # たいふう こがらし はるかぜ まつかぜ
    (0x4C8AE, 12, "BTL MSG SPD "),    # バトルのメッセージそくど
    (0x4C8BD, 1, " "),                # clear dakuten
    (0x4C8C1, 23, " MAX   FAST  NORM  SLOW"),
    (0x4C8DE, 8, "FIELD   "),         # ふだんのコマンド
    (0x4C8E9, 1, " "),                # clear dakuten
    (0x4C8ED, 11, " REMEMBER  "),     #  えいきゅうにつづける
    (0x4C8FB, 1, " "),                # clear dakuten
    (0x4C8FF, 11, " RESET CMD "),     #  コマンドごとになおす
    (0x4C910, 8, "BATTLE  "),         # バトルのコマンド
    (0x4C91B, 1, " "),                # clear dakuten
    (0x4C91F, 11, " REMEMBER  "),     #  えいきゅうにつづける
    (0x4C92D, 5, "     "),            # clear dakuten
    (0x4C935, 10, " PER BTL  "),      #  バトルごとになおす
    (0x4C942, 5, "     "),            # clear dakuten
    (0x4C94A, 10, " PER TURN "),      #  ターンごとになおす
    (0x4C961, 4, "WHO?"),             # だれの?
    (0x4C96A, 4, "OLD "),             # いままで
    (0x4C984, 4, "NEW "),             # これから
    (0x4C9AA, 3, "EQP"),              # そうび
    (0x4C9B3, 12, "BTL MSG SPD "),    # バトルのメッセージそくど
    (0x4C9C2, 1, " "),                # clear dakuten
    (0x4C9C6, 22, "MAX   FAST  NORM  SLOW"),
    (0x4C9E2, 4, "WHO?"),             # だれに?
    (0x4C9EB, 3, "MAG"),              # まほう
    (0x4C9F3, 3, "MAG"),              # まほう
    (0x4C9FB, 4, "WHO?"),             # だれの?
    (0x4CA04, 3, "GO "),              # どこへ
    (0x4CA0A, 5, "EXIT "),            # そとにでる
    (0x4CA14, 3, "GO "),              # どこへ
    (0x4CA1A, 5, "EXIT "),            # そとにでる

    # --- Starting Area & Party Names (Bank $09 / $0A / $0C) ---
    (0x4C0AB, 6, "LULUA "),           # ルルアのもり (Starting Forest)
    (0x488D7, 3, "RYU"),              # リュウ (Party table)
    (0x56D49, 3, "RYU"),              # リュウ (Battle name table)
    # Battle HUD Party Names (Bank $0A, 5-byte slots at 0x55321+)
    (0x55321, 5, "RYU"),
    (0x55326, 5, "DORAN"),
    (0x5532B, 5, "AREI"),
    (0x55330, 5, "FANA"),
    (0x55335, 5, "LUNA"),
    (0x5533A, 5, "RMITA"),
    (0x5533F, 5, "RUDO"),
    (0x55344, 5, "TAOHO"),
    # Field HUD Party Names (Bank $0C, 6-byte slots at 0x65531+)
    (0x65531, 6, "RYU"),
    (0x65537, 6, "DORAN"),
    (0x6553D, 6, "AREI"),
    (0x65543, 6, "FANA"),
    (0x65549, 6, "LUNA"),
    (0x6554F, 6, "REMITA"),
    (0x65555, 6, "RUDO"),
    (0x6555B, 6, "TAO HO"),
    # Equip-screen single-char Party Initials (replaces katakana リドアフルレルタ -> RDAFLMUT)
    (0x29B54, 8, "RDAFLMUT"),
    (0x2F2BF, 8, "RDAFLMUT"),
    (0x62D01, 8, "RDAFLMUT"),
    # Item-window remaining-slots label (Bank $09 code immediates: LDA #$2091 / LDA #$20A4 = あと -> FR)
    (0x4B29C, 1, "F"),                # あ -> F (FR99 = Free 99 slots)
    (0x4B2A3, 1, "R"),                # と -> R

    # Item Category, Shop, Vault & Inn Window Headers (Bank $05, 0x2EBC0+)
    (0x2EBC2, 4, "BUY "),             # かう
    (0x2EBCC, 4, "SELL"),             # うる
    (0x2EBD6, 1, " "),                # clear dakuten
    (0x2EBD9, 4, "STOR"),             # あずける
    (0x2EBE1, 1, " "),                # clear dakuten
    (0x2EBE3, 4, "TAKE"),             # ひきだす
    (0x2EBF0, 4, "TOOL"),             # こどうぐ
    (0x2EBFA, 4, "KEY "),             # いろいろ
    (0x2EC04, 4, "BTL "),             # せんとう
    (0x2EC0E, 4, "GEAR"),             # ぶそうぐ
    (0x2EC1C, 5, "STAY "),            # とまる
    (0x2EC28, 5, "LEAVE"),            # とまらない

    # --- Battle Commands, Tactics & Status Labels (Bank $0A, 0x5524A+ & 0x56A58+) ---
    (0x5524A, 4, "ATK "),             # こうげき
    (0x5524F, 4, "DEF "),             # ぼうぎょ
    (0x55254, 4, "GRD "),             # えんご
    (0x55259, 3, "MAG"),              # まほう
    (0x5525E, 3, "ITM"),              # どうぐ
    (0x55263, 4, "TALK"),             # そうだん
    (0x55268, 4, "STRK"),             # ゆうげき
    (0x5526D, 3, "RUN"),              # にげる
    (0x55271, 5, "DEF! "),            # ぼうぎょ!
    (0x55276, 5, "BLOW!"),            # ふっとび!
    (0x5527C, 4, "SPEC"),             # とくげき
    (0x56A5D, 3, "STR"),              # つよさ
    (0x56A61, 3, "DEF"),              # まもり
    (0x56A65, 3, "SPD"),              # はやさ
    (0x56A69, 3, "WIS"),              # ちとく
    (0x56A6D, 2, "LK"),               # うん
    (0x56A7A, 4, "STA "),             # スタミナ
    (0x56A80, 24, "ATK :    MAG :    RUN : "),  # こうげき:    まほう:    にげる :
    (0x56A99, 24, "SPEC:    ITEM:    TALK: "),  # とくげき:    どうぐ:    そうだん:
    (0x56AB2, 24, "ON STRK :    MID-ATK :  "),  # ゆうげきするたび:    こうげきとちゅう:
    (0x56ACB, 18, " " * 18),                    # clear dakuten
    (0x56ADE, 24, "ON DEF  :    ON DODGE:  "),  # ぼうぎょするたび:    ダメージをかわす:
    (0x56AF7, 18, " " * 18),                    # clear dakuten
    (0x56B0A, 24, "ON GUARD:    ON HIT  :  "),  # えんごをするたび:    ダメージをうける:
    (0x56B7F, 3, "HOW"),                        # なにで
    (0x56B88, 10, " " * 10),                    # clear dakuten
    (0x56B93, 10, " FOOD    ×"),               #  おいしいたべもの×
    (0x56BA2, 10, " FINE GEM×"),               #  きれいなほうせき×
    (0x56BAD, 4, "    "),                       # clear dakuten
    (0x56BB2, 8, " TALK   "),                   #  ことばでさそう
    (0x56BC6, 11, "ATK   STRK "),     # こうげき  ゆうげき
    (0x56BD3, 11, "MAG   DEF  "),     # まほう   ぼうぎょ
    (0x56BE0, 11, "RUN   DEF  "),     # にげる   ぼうぎょ
    (0x56BED, 11, "ITM   TALK "),     # どうぐ   そうだん
    (0x56BFA, 7, " AUTO  "),          #  まかせる
]


def fix_snes_checksum(rom: bytearray, header_offset: int = 0x7FC0):
    """Recalculate standard SNES LoROM internal checksum & complement."""
    # Zero out checksum bytes before summing, or set dummy complement pair that sums to 0x1FE
    rom[header_offset + 0x1C : header_offset + 0x20] = b"\xFF\xFF\x00\x00"
    total = sum(rom) & 0xFFFF
    comp = total ^ 0xFFFF
    struct.pack_into("<HH", rom, header_offset + 0x1C, comp, total)


def _bps_varint(n: int) -> bytes:
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def create_bps(source: bytes, target: bytes) -> bytes:
    """Create a valid, compact BPS patch (SourceRead + TargetRead + TargetCopy RLE for 2MB expansion)."""
    out = bytearray(b"BPS1")
    out += _bps_varint(len(source))
    out += _bps_varint(len(target))
    out += _bps_varint(0)  # metadata length = 0

    n = len(target)
    i = 0
    tgt_rel_offset = 0

    def emit_signed(val: int):
        nonlocal out
        enc = ((-val) << 1) | 1 if val < 0 else (val << 1)
        out += _bps_varint(enc)

    while i < n:
        # 1. Count matching SourceRead run
        s_start = i
        while i < n and i < len(source) and source[i] == target[i]:
            i += 1
        if i > s_start:
            length = i - s_start
            out += _bps_varint(((length - 1) << 2) | 0)  # Action 0: SourceRead

        if i >= n:
            break

        # 2. Check for long identical-byte run (e.g. 0xFF padding in expanded 2MB banks) -> TargetCopy!
        if i > 0 and target[i] == target[i - 1]:
            r_start = i
            val = target[i]
            while i < n and target[i] == val and (i >= len(source) or source[i] != target[i]):
                i += 1
            if i - r_start >= 16:
                length = i - r_start
                out += _bps_varint(((length - 1) << 2) | 3)  # Action 3: TargetCopy
                copy_from = r_start - 1
                delta = copy_from - tgt_rel_offset
                emit_signed(delta)
                tgt_rel_offset = copy_from + length
                continue
            else:
                i = r_start

        # 3. Count differing TargetRead run (stopping early if a long RLE run starts)
        t_start = i
        while i < n and (i >= len(source) or source[i] != target[i]):
            if i > t_start and i + 16 < n and target[i] == target[i - 1] and target[i : i + 16] == bytes([target[i]]) * 16:
                break
            i += 1
        if i > t_start:
            length = i - t_start
            out += _bps_varint(((length - 1) << 2) | 1)  # Action 1: TargetRead
            out += target[t_start:i]

    out += struct.pack("<I", zlib.crc32(source) & 0xFFFFFFFF)
    out += struct.pack("<I", zlib.crc32(target) & 0xFFFFFFFF)
    out += struct.pack("<I", zlib.crc32(out) & 0xFFFFFFFF)
    return bytes(out)


def apply_bps(source: bytes, patch: bytes) -> bytes:
    """Minimal BPS applier for deterministic roundtrip verification."""
    assert patch[:4] == b"BPS1", "Invalid BPS header"
    expected_patch_crc = struct.unpack_from("<I", patch, len(patch) - 4)[0]
    assert (zlib.crc32(patch[:-4]) & 0xFFFFFFFF) == expected_patch_crc, "Patch CRC32 mismatch"
    expected_src_crc = struct.unpack_from("<I", patch, len(patch) - 12)[0]
    expected_tgt_crc = struct.unpack_from("<I", patch, len(patch) - 8)[0]
    assert (zlib.crc32(source) & 0xFFFFFFFF) == expected_src_crc, "Source CRC32 mismatch"

    pos = 4
    def read_varint():
        nonlocal pos
        data = 0; shift = 1
        while True:
            x = patch[pos]; pos += 1
            data += (x & 0x7F) * shift
            if x & 0x80: return data
            shift <<= 7; data += shift

    src_size = read_varint()
    tgt_size = read_varint()
    meta_size = read_varint()
    pos += meta_size
    assert src_size == len(source)

    out = bytearray()
    tgt_rel_offset = 0
    end_pos = len(patch) - 12
    while pos < end_pos:
        cmd = read_varint()
        action = cmd & 3
        length = (cmd >> 2) + 1
        if action == 0:  # SourceRead
            out += source[len(out) : len(out) + length]
        elif action == 1:  # TargetRead
            out += patch[pos : pos + length]
            pos += length
        elif action == 3:  # TargetCopy
            d = read_varint()
            delta = -(d >> 1) if (d & 1) else (d >> 1)
            tgt_rel_offset += delta
            for _ in range(length):
                out.append(out[tgt_rel_offset])
                tgt_rel_offset += 1
        else:
            raise NotImplementedError(f"Action {action} not used by encoder")
    assert len(out) == tgt_size
    assert (zlib.crc32(out) & 0xFFFFFFFF) == expected_tgt_crc, "Target CRC32 mismatch"
    return bytes(out)


def build():
    src = ORIG_ROM.read_bytes()
    rom = bytearray(src)

    for offset, max_len, text in INPLACE_PATCHES:
        enc = encode_ascii(text)
        if len(enc) > max_len:
            raise ValueError(f"Overflow at 0x{offset:05X}: {text!r} ({len(enc)} > {max_len})")
        rom[offset : offset + max_len] = enc + bytes([0x00] * (max_len - len(enc)))

    # Inject 8x8 2bpp lowercase font (a-z + ') into Bank $15 Block 0
    f_orig, f_new = font_patch.inject_lowercase_font(rom)
    print(f"OK! Lowercase font injected in Bank $15 (b0: {f_orig}B -> {f_new}B)")

    # Reinsert linted English tables (Bank $09 / $0A) if tables_en.json exists
    tbl_info = reinsert_tables.apply_table_translations(rom)
    print(f"OK! Tables reinserted: {tbl_info}")

    # Reinsert linted English story dialogues (Bank $0E / $0F -> expanded $20+)
    st_info = reinsert_story.apply_story_translations(rom, STORY_TRANSLATION_FILES)
    print(f"OK! Story reinserted: {st_info}")

    # Patch opening intro cutscene graphics (Cockpit + Post-crash scroll -> expanded Bank $22)
    intro_info = intro_patch.patch_intro_cutscene(rom, src)
    print(f"OK! Intro cutscene graphics patched: {intro_info}")

    # Repack all 291 Bank $03 battle messages, 107 Bank $0A battle names, 27 special attacks & Bank $0C tilemaps
    btl_info = reinsert_battle.apply_battle_translations(rom)
    print(f"OK! Battle messages, names, specials & tilemaps reinserted: {btl_info}")

    # Repack all 119 Bank $0A blk 0 system dialogues (Inns/Shops/Vaults/Medics/Temples -> Bank $23, ResID 162)
    sys_info = reinsert_system.apply_system_translations(rom)
    print(f"OK! System dialogues reinserted: {sys_info}")

    # Bank $0A (+0x20 encoded) STAT screen, Battle Result, Shards, Talk & Config UI windows (0x51C6D..0x52043)
    def enc_story_inplace(s: str) -> bytes:
        return bytes((b + 0x20) & 0xFF for b in encode_ascii(s))

    b0a_story_ui_patches = [
        # Battle Victory EXP / GOLD box
        (0x51C6D, 8, "GOT EXP:"),          # かくとくEXP:
        (0x51C89, 9, "GOT GOLD:"),         # かくとくGOLD:
        # Magic Shards counters (3 copies)
        (0x51CC2, 8, "SHARDS :"),          # ませきのかけら:
        (0x51D22, 8, "SHARDS :"),          # ませきのかけら:
        (0x51D64, 8, "SHARDS :"),          # ませきのかけら:
        # Battle / Item / Talk submenus
        (0x51CD3, 3, "USE"),               # つかう
        (0x51CD7, 4, "    "),              # clear dakuten
        (0x51CDD, 3, "EQP"),               # そうひ
        (0x51CE3, 4, "BLTZ"),              # そっこう
        (0x51CEA, 4, "BLND"),              # くらます
        (0x51CEF, 2, "  "),                # clear dakuten
        (0x51CF3, 4, "BRIB"),              # はらまき
        (0x51D31, 3, "   "),               # clear dakuten
        (0x51D36, 3, "RUN"),               # にける
        (0x51D73, 3, "   "),               # clear dakuten
        (0x51D78, 4, "DFCT"),              # ねかえり
        (0x51D7F, 4, "CHRM"),              # ゆうわく
        (0x51D86, 4, "DEAL"),              # とりひき
        (0x51D8B, 7, "       "),           # clear dakuten
        (0x51D94, 8, "FOOD    "),          # おいしいたへもの
        (0x51DA2, 8, "FINE GEM"),          # きれいなほうせき
        (0x51DAE, 5, "     "),             # clear dakuten
        (0x51DB5, 4, "TALK"),              # ことはて
        (0x51DD6, 4, "STAT"),              # ようだい
        (0x51DDD, 4, "SPD "),              # かたりて
        (0x51DE4, 3, "MEM"),               # きおく
        (0x51DE9, 8, "        "),          # clear dakuten
        (0x51DF3, 8, "FOOD    "),          # おいしいたへもの
        (0x51E01, 8, "FINE GEM"),          # きれいなほうせき
        # Bank $0A Config menu copy (0x51E16..0x51EFF)
        (0x51E16, 10, " " * 10),           # clear dakuten
        (0x51E22, 9, "FIELD MSG"),         # ふだんのメッセ-シ
        (0x51E2C, 10, " " * 10),           # clear dakuten
        (0x51E38, 9, "BTL MSG  "),         # ハトルのメッセ-シ
        (0x51E42, 24, " " * 24),           # clear dakuten
        (0x51E5C, 21, "MAX   FAST  NORM SLOW"),  # たいふう  こからし  はるかせ  まつかせ
        (0x51E72, 10, " " * 10),           # clear dakuten
        (0x51E7E, 11, "FIELD MEM  "),      # ふたんのコマントきおく
        (0x51E8A, 8, " " * 8),             # clear dakuten
        (0x51E94, 11, "BATTLE MEM "),      # ハトルのコマントきおく
        (0x51EA0, 9, " " * 9),             # clear dakuten
        (0x51EAB, 10, "REMEMBER  "),       # えいきゅうにつつける
        (0x51EB6, 6, " " * 6),             # clear dakuten
        (0x51EBE, 10, "RESET CMD "),       # コマントことになおす
        (0x51EC9, 9, " " * 9),             # clear dakuten
        (0x51ED4, 10, "REMEMBER  "),       # えいきゅうにつつける
        (0x51EDF, 5, " " * 5),             # clear dakuten
        (0x51EE6, 9, "PER BTL  "),         # ハトルことになおす
        (0x51EF0, 5, " " * 5),             # clear dakuten
        (0x51EF7, 9, "PER TURN "),         # タ-ンことになおす
        # STAT screen labels (0x51F3F..0x52043)
        (0x51F3F, 4, "STR:"),              # つよさ:
        (0x51F5C, 4, "DEF:"),              # まもり:
        (0x51F79, 4, "SPD:"),              # はやさ:
        (0x51F96, 4, "WIS:"),              # ちとく:
        (0x51FB3, 4, "LUK:"),              # うん :
        (0x51FDD, 3, "WP:"),               # ぶき:
        (0x51FE9, 4, "ARM:"),              # よろい:
        (0x52016, 3, "SH:"),               # たて:
        (0x52022, 4, "HLM:"),              # かぶと:
        (0x52036, 3, "USE"),               # つかう
        (0x5203A, 4, "    "),              # clear dakuten
        (0x52040, 3, "RMV"),               # はすす
    ]
    for off, mlen, txt in b0a_story_ui_patches:
        enc = enc_story_inplace(txt)
        assert len(enc) <= mlen, f"Bank $0A story-UI overflow at 0x{off:05X}: {txt!r}"
        rom[off : off + mlen] = enc + bytes([0x20] * (mlen - len(enc)))

    fix_snes_checksum(rom)
    OUT_ROM.parent.mkdir(parents=True, exist_ok=True)
    OUT_ROM.write_bytes(rom)

    bps = create_bps(src, bytes(rom))
    OUT_BPS.write_bytes(bps)

    # Deterministic roundtrip verification!
    rebuilt = apply_bps(src, bps)
    assert rebuilt == bytes(rom), "BPS roundtrip failed!"
    print(f"OK! Patched {len(INPLACE_PATCHES)} strings -> {OUT_ROM.name}")
    print(f"OK! BPS patch verified ({len(bps)} bytes) -> {OUT_BPS.name}")


if __name__ == "__main__":
    build()
