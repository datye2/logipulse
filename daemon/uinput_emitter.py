"""
Pure-Python Linux /dev/uinput virtual keyboard & mouse emitter.
Zero external C dependencies — uses Linux kernel <linux/uinput.h> ioctls directly.
Works on both Wayland (GNOME/KDE/Sway) and X11.
Thread-safe and supports combos, mouse clicks, scroll, and ASCII text typing.
"""

import fcntl
import os
import struct
import threading
import time
from typing import Iterable, List, Optional, Tuple

# Event types (linux/input-event-codes.h)
EV_SYN = 0x00
EV_KEY = 0x01
EV_REL = 0x02

SYN_REPORT = 0x00

# Relative axes
REL_X = 0x00
REL_Y = 0x01
REL_HWHEEL = 0x06
REL_WHEEL = 0x08

# uinput ioctl numbers (x86_64 / arm64 Linux)
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_SET_RELBIT = 0x40045566

BUS_VIRTUAL = 0x06

# Comprehensive Linux KEY_* and BTN_* code mapping
KEY_CODES = {
    "KEY_ESC": 1,
    "KEY_1": 2, "KEY_2": 3, "KEY_3": 4, "KEY_4": 5, "KEY_5": 6,
    "KEY_6": 7, "KEY_7": 8, "KEY_8": 9, "KEY_9": 10, "KEY_0": 11,
    "KEY_MINUS": 12, "KEY_EQUAL": 13, "KEY_BACKSPACE": 14, "KEY_TAB": 15,
    "KEY_Q": 16, "KEY_W": 17, "KEY_E": 18, "KEY_R": 19, "KEY_T": 20,
    "KEY_Y": 21, "KEY_U": 22, "KEY_I": 23, "KEY_O": 24, "KEY_P": 25,
    "KEY_LEFTBRACE": 26, "KEY_RIGHTBRACE": 27, "KEY_ENTER": 28,
    "KEY_LEFTCTRL": 29,
    "KEY_A": 30, "KEY_S": 31, "KEY_D": 32, "KEY_F": 33, "KEY_G": 34,
    "KEY_H": 35, "KEY_J": 36, "KEY_K": 37, "KEY_L": 38,
    "KEY_SEMICOLON": 39, "KEY_APOSTROPHE": 40, "KEY_GRAVE": 41,
    "KEY_LEFTSHIFT": 42, "KEY_BACKSLASH": 43,
    "KEY_Z": 44, "KEY_X": 45, "KEY_C": 46, "KEY_V": 47, "KEY_B": 48,
    "KEY_N": 49, "KEY_M": 50,
    "KEY_COMMA": 51, "KEY_DOT": 52, "KEY_SLASH": 53,
    "KEY_RIGHTSHIFT": 54, "KEY_KPASTERISK": 55, "KEY_LEFTALT": 56,
    "KEY_SPACE": 57, "KEY_CAPSLOCK": 58,
    "KEY_F1": 59, "KEY_F2": 60, "KEY_F3": 61, "KEY_F4": 62, "KEY_F5": 63,
    "KEY_F6": 64, "KEY_F7": 65, "KEY_F8": 66, "KEY_F9": 67, "KEY_F10": 68,
    "KEY_F11": 87, "KEY_F12": 88,
    "KEY_F13": 183, "KEY_F14": 184, "KEY_F15": 185, "KEY_F16": 186,
    "KEY_F17": 187, "KEY_F18": 188, "KEY_F19": 189, "KEY_F20": 190,
    "KEY_RIGHTCTRL": 97, "KEY_SYSRQ": 99, "KEY_RIGHTALT": 100,
    "KEY_HOME": 102, "KEY_UP": 103, "KEY_PAGEUP": 104,
    "KEY_LEFT": 105, "KEY_RIGHT": 106,
    "KEY_END": 107, "KEY_DOWN": 108, "KEY_PAGEDOWN": 109,
    "KEY_INSERT": 110, "KEY_DELETE": 111,
    # Media & System
    "KEY_MUTE": 113, "KEY_VOLUMEDOWN": 114, "KEY_VOLUMEUP": 115,
    "KEY_LEFTMETA": 125, "KEY_RIGHTMETA": 126,
    "KEY_COMPOSE": 127,
    "KEY_CALC": 140, "KEY_SLEEP": 142, "KEY_FILE": 144, "KEY_WWW": 150,
    "KEY_SCREENLOCK": 152,
    "KEY_NEXTSONG": 163, "KEY_PLAYPAUSE": 164, "KEY_PREVIOUSSONG": 165,
    "KEY_STOPCD": 166,
    "KEY_BRIGHTNESSDOWN": 224, "KEY_BRIGHTNESSUP": 225,
    "KEY_MICMUTE": 248,
    # Mouse buttons
    "BTN_LEFT": 0x110,
    "BTN_RIGHT": 0x111,
    "BTN_MIDDLE": 0x112,
    "BTN_SIDE": 0x113,   # Mouse Back
    "BTN_EXTRA": 0x114,  # Mouse Forward
}

# US QWERTY character -> (KEY_*, needs_shift)
CHAR_TO_KEY: dict[str, Tuple[str, bool]] = {
    " ": ("KEY_SPACE", False),
    "\n": ("KEY_ENTER", False),
    "\t": ("KEY_TAB", False),
    "-": ("KEY_MINUS", False), "_": ("KEY_MINUS", True),
    "=": ("KEY_EQUAL", False), "+": ("KEY_EQUAL", True),
    "[": ("KEY_LEFTBRACE", False), "{": ("KEY_LEFTBRACE", True),
    "]": ("KEY_RIGHTBRACE", False), "}": ("KEY_RIGHTBRACE", True),
    "\\": ("KEY_BACKSLASH", False), "|": ("KEY_BACKSLASH", True),
    ";": ("KEY_SEMICOLON", False), ":": ("KEY_SEMICOLON", True),
    "'": ("KEY_APOSTROPHE", False), '"': ("KEY_APOSTROPHE", True),
    "`": ("KEY_GRAVE", False), "~": ("KEY_GRAVE", True),
    ",": ("KEY_COMMA", False), "<": ("KEY_COMMA", True),
    ".": ("KEY_DOT", False), ">": ("KEY_DOT", True),
    "/": ("KEY_SLASH", False), "?": ("KEY_SLASH", True),
    "!": ("KEY_1", True), "@": ("KEY_2", True), "#": ("KEY_3", True),
    "$": ("KEY_4", True), "%": ("KEY_5", True), "^": ("KEY_6", True),
    "&": ("KEY_7", True), "*": ("KEY_8", True), "(": ("KEY_9", True),
    ")": ("KEY_0", True),
}
for _c in "abcdefghijklmnopqrstuvwxyz":
    CHAR_TO_KEY[_c] = (f"KEY_{_c.upper()}", False)
    CHAR_TO_KEY[_c.upper()] = (f"KEY_{_c.upper()}", True)
for _d in "0123456789":
    CHAR_TO_KEY[_d] = (f"KEY_{_d}", False)


class UInputEmitter:
    """Creates a virtual input device via /dev/uinput and injects key/mouse events."""

    def __init__(self, name: str = "LogiPulse Virtual Input"):
        self.name = name
        self.fd: Optional[int] = None
        self.available = False
        self.error: Optional[str] = None
        self._lock = threading.Lock()
        self._open()

    def _open(self) -> None:
        try:
            fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
            fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
            fcntl.ioctl(fd, UI_SET_EVBIT, EV_REL)
            fcntl.ioctl(fd, UI_SET_EVBIT, EV_SYN)

            for code in KEY_CODES.values():
                fcntl.ioctl(fd, UI_SET_KEYBIT, code)

            for rel in (REL_X, REL_Y, REL_WHEEL, REL_HWHEEL):
                fcntl.ioctl(fd, UI_SET_RELBIT, rel)

            name_bytes = self.name.encode("utf-8")[:79].ljust(80, b"\x00")
            header = struct.pack("80sHHHHI", name_bytes, BUS_VIRTUAL, 0x046D, 0xCAFE, 1, 0)
            abs_zeros = b"\x00" * (64 * 4 * 4)
            os.write(fd, header + abs_zeros)
            fcntl.ioctl(fd, UI_DEV_CREATE)

            self.fd = fd
            self.available = True
            self.error = None
        except Exception as exc:
            self.available = False
            self.error = str(exc)
            self.fd = None

    def _emit_unlocked(self, ev_type: int, code: int, value: int) -> None:
        if self.fd is None:
            return
        now = time.time()
        sec = int(now)
        usec = int((now - sec) * 1_000_000)
        ev = struct.pack("llHHi", sec, usec, ev_type, code, value)
        os.write(self.fd, ev)

    def _syn_unlocked(self) -> None:
        self._emit_unlocked(EV_SYN, SYN_REPORT, 0)

    def send_keypress(self, keys: Iterable[str], hold_ms: int = 16) -> List[str]:
        """Press all keys in order, hold briefly, then release in reverse order."""
        raw_list = [k.strip().upper() for k in keys if k and k.strip()]
        if raw_list == ["BTN_DOUBLE_LEFT"]:
            self.send_keypress(["BTN_LEFT"], hold_ms=14)
            time.sleep(0.045)
            return self.send_keypress(["BTN_LEFT"], hold_ms=14)

        codes: List[int] = []
        resolved: List[str] = []
        for key_name in raw_list:
            if key_name in KEY_CODES:
                codes.append(KEY_CODES[key_name])
                resolved.append(key_name)
        if not codes or self.fd is None:
            return resolved

        with self._lock:
            for c in codes:
                self._emit_unlocked(EV_KEY, c, 1)
            self._syn_unlocked()

        time.sleep(max(0.005, hold_ms / 1000.0))

        with self._lock:
            for c in reversed(codes):
                self._emit_unlocked(EV_KEY, c, 0)
            self._syn_unlocked()
        return resolved

    def type_text(self, text: str, delay_ms: int = 10) -> int:
        """Type an ASCII text string via uinput keystrokes."""
        if self.fd is None or not text:
            return 0
        typed = 0
        delay_s = max(0.004, delay_ms / 1000.0)
        for ch in text:
            mapping = CHAR_TO_KEY.get(ch)
            if not mapping:
                continue
            key_name, shifted = mapping
            seq = ["KEY_LEFTSHIFT", key_name] if shifted else [key_name]
            self.send_keypress(seq, hold_ms=8)
            typed += 1
            time.sleep(delay_s)
        return typed

    def send_scroll(self, vertical: int = 0, horizontal: int = 0) -> None:
        if self.fd is None:
            return
        with self._lock:
            if vertical:
                self._emit_unlocked(EV_REL, REL_WHEEL, vertical)
            if horizontal:
                self._emit_unlocked(EV_REL, REL_HWHEEL, horizontal)
            self._syn_unlocked()

    def close(self) -> None:
        with self._lock:
            if self.fd is not None:
                try:
                    fcntl.ioctl(self.fd, UI_DEV_DESTROY)
                except Exception:
                    pass
                try:
                    os.close(self.fd)
                except Exception:
                    pass
                self.fd = None
                self.available = False
