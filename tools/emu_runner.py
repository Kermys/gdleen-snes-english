#!/usr/bin/env python3
"""Headless SNES runner using libretro (bsnes_mercury_accuracy) via ctypes.

Supports frame stepping, joypad input, savestates, WRAM/VRAM dumps,
and compact contact-sheet PNG generation for token-efficient visual checks.
"""

import ctypes
import os
from pathlib import Path
from PIL import Image, ImageDraw

DEFAULT_CORE = "/usr/lib/x86_64-linux-gnu/libretro/bsnes_mercury_accuracy_libretro.so"
DEFAULT_ROM = str(Path(__file__).resolve().parent.parent / "rom" / "Gdleen (Japan) (Rev 1).sfc")

# Libretro constants
RETRO_ENVIRONMENT_SET_PIXEL_FORMAT = 10
RETRO_PIXEL_FORMAT_0RGB1555 = 0
RETRO_PIXEL_FORMAT_XRGB8888 = 1
RETRO_PIXEL_FORMAT_RGB565 = 2

RETRO_DEVICE_JOYPAD = 1
RETRO_MEMORY_SAVE_RAM = 0
RETRO_MEMORY_SYSTEM_RAM = 2
RETRO_MEMORY_VIDEO_RAM = 3

BUTTONS = {
    "B": 0,
    "Y": 1,
    "SELECT": 2,
    "START": 3,
    "UP": 4,
    "DOWN": 5,
    "LEFT": 6,
    "RIGHT": 7,
    "A": 8,
    "X": 9,
    "L": 10,
    "R": 11,
}


class RetroGameInfo(ctypes.Structure):
    _fields_ = [
        ("path", ctypes.c_char_p),
        ("data", ctypes.c_void_p),
        ("size", ctypes.c_size_t),
        ("meta", ctypes.c_char_p),
    ]


ENV_CB = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_uint, ctypes.c_void_p)
VIDEO_CB = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_size_t)
AUDIO_CB = ctypes.CFUNCTYPE(None, ctypes.c_int16, ctypes.c_int16)
AUDIO_BATCH_CB = ctypes.CFUNCTYPE(ctypes.c_size_t, ctypes.POINTER(ctypes.c_int16), ctypes.c_size_t)
INPUT_POLL_CB = ctypes.CFUNCTYPE(None)
INPUT_STATE_CB = ctypes.CFUNCTYPE(ctypes.c_int16, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint)


class SnesEmulator:
    def __init__(self, rom_path: str = DEFAULT_ROM, core_path: str = DEFAULT_CORE):
        self.rom_path = str(rom_path)
        self.core = ctypes.CDLL(core_path)
        self.pixel_format = RETRO_PIXEL_FORMAT_0RGB1555
        self.last_frame = None  # (bytes, width, height, pitch, pixel_format)
        self.pressed = set()
        self.rom_buf = None
        self.frame_count = 0

        self._bind_api()
        self._register_callbacks()
        self.core.retro_init()
        self._load_rom(self.rom_path)

    def _bind_api(self):
        c = self.core
        c.retro_set_environment.argtypes = [ENV_CB]
        c.retro_set_video_refresh.argtypes = [VIDEO_CB]
        c.retro_set_audio_sample.argtypes = [AUDIO_CB]
        c.retro_set_audio_sample_batch.argtypes = [AUDIO_BATCH_CB]
        c.retro_set_input_poll.argtypes = [INPUT_POLL_CB]
        c.retro_set_input_state.argtypes = [INPUT_STATE_CB]
        c.retro_load_game.argtypes = [ctypes.POINTER(RetroGameInfo)]
        c.retro_load_game.restype = ctypes.c_bool
        c.retro_serialize_size.restype = ctypes.c_size_t
        c.retro_serialize.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        c.retro_serialize.restype = ctypes.c_bool
        c.retro_unserialize.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        c.retro_unserialize.restype = ctypes.c_bool
        c.retro_get_memory_data.argtypes = [ctypes.c_uint]
        c.retro_get_memory_data.restype = ctypes.c_void_p
        c.retro_get_memory_size.argtypes = [ctypes.c_uint]
        c.retro_get_memory_size.restype = ctypes.c_size_t

    def _register_callbacks(self):
        def on_env(cmd, data):
            if cmd == RETRO_ENVIRONMENT_SET_PIXEL_FORMAT and data:
                self.pixel_format = ctypes.cast(data, ctypes.POINTER(ctypes.c_uint)).contents.value
                return True
            return False

        def on_video(data, width, height, pitch):
            if data and width > 0 and height > 0:
                buf = ctypes.string_at(data, pitch * height)
                self.last_frame = (buf, width, height, pitch, self.pixel_format)

        def on_audio(left, right):
            pass

        def on_audio_batch(data, frames):
            return frames

        def on_input_poll():
            pass

        def on_input_state(port, device, index, button_id):
            if port == 0 and device == RETRO_DEVICE_JOYPAD and button_id in self.pressed:
                return 1
            return 0

        # Keep strong references on self so GC doesn't collect callbacks
        self._cb_env = ENV_CB(on_env)
        self._cb_video = VIDEO_CB(on_video)
        self._cb_audio = AUDIO_CB(on_audio)
        self._cb_audio_batch = AUDIO_BATCH_CB(on_audio_batch)
        self._cb_input_poll = INPUT_POLL_CB(on_input_poll)
        self._cb_input_state = INPUT_STATE_CB(on_input_state)

        self.core.retro_set_environment(self._cb_env)
        self.core.retro_set_video_refresh(self._cb_video)
        self.core.retro_set_audio_sample(self._cb_audio)
        self.core.retro_set_audio_sample_batch(self._cb_audio_batch)
        self.core.retro_set_input_poll(self._cb_input_poll)
        self.core.retro_set_input_state(self._cb_input_state)

    def _load_rom(self, rom_path: str):
        raw = Path(rom_path).read_bytes()
        self.rom_buf = ctypes.create_string_buffer(raw, len(raw))
        info = RetroGameInfo(
            path=rom_path.encode("utf-8"),
            data=ctypes.cast(self.rom_buf, ctypes.c_void_p),
            size=len(raw),
            meta=None,
        )
        if not self.core.retro_load_game(ctypes.byref(info)):
            raise RuntimeError(f"Failed to load ROM: {rom_path}")

    def step(self, frames: int = 1, buttons=None):
        """Advance emulation by `frames`. Optionally hold `buttons` (list of names)."""
        if buttons:
            self.pressed = {BUTTONS[b.upper()] for b in buttons}
        else:
            self.pressed = set()
        for _ in range(frames):
            self.core.retro_run()
            self.frame_count += 1
        self.pressed = set()

    def tap(self, button: str, hold_frames: int = 6, wait_after: int = 30):
        self.step(hold_frames, buttons=[button])
        self.step(wait_after)

    def screenshot(self) -> Image.Image:
        if not self.last_frame:
            raise RuntimeError("No video frame captured yet")
        buf, w, h, pitch, fmt = self.last_frame
        if fmt == RETRO_PIXEL_FORMAT_XRGB8888 or pitch >= w * 4:
            img = Image.frombytes("RGBX", (w, h), buf, "raw", "BGRX", pitch, 1).convert("RGB")
        elif fmt == RETRO_PIXEL_FORMAT_RGB565:
            rgb = bytearray(w * h * 3)
            idx = 0
            for y in range(h):
                row = buf[y * pitch : y * pitch + w * 2]
                for x in range(0, w * 2, 2):
                    px = row[x] | (row[x + 1] << 8)
                    rgb[idx] = ((px >> 11) & 0x1F) << 3
                    rgb[idx + 1] = ((px >> 5) & 0x3F) << 2
                    rgb[idx + 2] = (px & 0x1F) << 3
                    idx += 3
            img = Image.frombytes("RGB", (w, h), bytes(rgb))
        else:
            rgb = bytearray(w * h * 3)
            idx = 0
            for y in range(h):
                row = buf[y * pitch : y * pitch + w * 2]
                for x in range(0, w * 2, 2):
                    px = row[x] | (row[x + 1] << 8)
                    rgb[idx] = ((px >> 10) & 0x1F) << 3
                    rgb[idx + 1] = ((px >> 5) & 0x1F) << 3
                    rgb[idx + 2] = (px & 0x1F) << 3
                    idx += 3
            img = Image.frombytes("RGB", (w, h), bytes(rgb))
        # Downscale 512x224 -> 256x224 (standard SNES aspect, keeps contact sheets tiny!)
        if w == 512 and h <= 240:
            img = img.resize((256, h), Image.NEAREST)
        return img

    def save_state(self, path: str):
        size = self.core.retro_serialize_size()
        buf = ctypes.create_string_buffer(size)
        if not self.core.retro_serialize(buf, size):
            raise RuntimeError("retro_serialize failed")
        Path(path).write_bytes(buf.raw)

    def load_state(self, path: str):
        data = Path(path).read_bytes()
        buf = ctypes.create_string_buffer(data, len(data))
        if not self.core.retro_unserialize(buf, len(data)):
            raise RuntimeError("retro_unserialize failed")

    def get_memory(self, mem_id: int) -> bytes:
        ptr = self.core.retro_get_memory_data(mem_id)
        size = self.core.retro_get_memory_size(mem_id)
        if not ptr or size == 0:
            return b""
        return ctypes.string_at(ptr, size)

    def close(self):
        self.core.retro_unload_game()
        self.core.retro_deinit()


def make_contact_sheet(labeled_images, cols: int = 3, pad: int = 8, scale: int = 1) -> Image.Image:
    """Combine [(label, PIL.Image), ...] into a single compact grid image."""
    if not labeled_images:
        raise ValueError("No images provided")
    norm = []
    for label, img in labeled_images:
        w, h = img.size
        if scale != 1:
            img = img.resize((w * scale, h * scale), Image.NEAREST)
        norm.append((label, img))
    cell_w = max(im.width for _, im in norm)
    cell_h = max(im.height for _, im in norm)
    label_h = 18
    rows = (len(norm) + cols - 1) // cols
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = rows * (cell_h + label_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, img) in enumerate(norm):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_w + pad)
        y = pad + r * (cell_h + label_h + pad)
        draw.text((x + 2, y + 2), label, fill=(240, 240, 120))
        sheet.paste(img, (x, y + label_h))
    return sheet


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent / "tests"
    out_dir = base / "screenshots"
    state_dir = base / "savestates"
    out_dir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)

    emu = SnesEmulator()
    snaps = []

    # Wait until title screen ("PUSH START") is up (~850 frames)
    emu.step(860)
    emu.save_state(str(state_dir / "01_title.state"))
    snaps.append(("01_title", emu.screenshot()))

    # Press START -> main menu (New Game / Continue)
    emu.tap("START", hold_frames=8, wait_after=90)
    emu.save_state(str(state_dir / "02_main_menu.state"))
    snaps.append(("02_main_menu", emu.screenshot()))

    # Press A -> New Game / Name entry or Intro
    emu.tap("A", hold_frames=8, wait_after=120)
    snaps.append(("03_after_A1", emu.screenshot()))

    # Press A again
    emu.tap("A", hold_frames=8, wait_after=180)
    emu.save_state(str(state_dir / "04_intro1.state"))
    snaps.append(("04_intro1", emu.screenshot()))

    # Wait / advance intro
    emu.step(240)
    snaps.append(("05_intro2", emu.screenshot()))

    emu.tap("A", hold_frames=8, wait_after=240)
    snaps.append(("06_intro3", emu.screenshot()))

    sheet = make_contact_sheet(snaps, cols=3)
    out_path = out_dir / "02_title_menu_intro.png"
    sheet.save(out_path)
    # Also dump VRAM at menu/intro for font analysis!
    (base / "vram_intro.bin").write_bytes(emu.get_memory(RETRO_MEMORY_VIDEO_RAM))
    print(f"Saved: {out_path} ({sheet.size}) + savestates + vram_intro.bin")
    emu.close()
