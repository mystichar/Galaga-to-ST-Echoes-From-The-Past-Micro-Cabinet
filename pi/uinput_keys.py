"""Virtual keyboard so the emulator can read the cabinet GPIO buttons."""

from __future__ import annotations

import os
import struct
import time

# linux/input-event-codes.h
KEY_CODES = {
    "KEY_UP": 103,
    "KEY_DOWN": 108,
    "KEY_LEFT": 105,
    "KEY_RIGHT": 106,
    "KEY_Z": 44,
    "KEY_X": 45,
    "KEY_C": 46,
    "KEY_ENTER": 28,
    "KEY_ESC": 1,
}

EV_KEY = 1
EV_SYN = 0
SYN_REPORT = 0
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502


class VirtualKeyboard:
    def __init__(self) -> None:
        import fcntl

        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        for code in KEY_CODES.values():
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
        # uinput_user_dev: name[80], id, ff_effects_max, abs arrays
        name = b"ST-TNG-ECHO cabinet".ljust(80, b"\0")
        blob = name + struct.pack("HHHH", 0x03, 0x1, 0x1, 1) + struct.pack("i", 0)
        blob += b"\0" * (64 * 4 * 4)
        os.write(self.fd, blob)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        time.sleep(0.2)
        self.state = {code: False for code in KEY_CODES.values()}

    def set_key(self, name: str, pressed: bool) -> None:
        code = KEY_CODES[name]
        if self.state[code] == pressed:
            return
        self.state[code] = pressed
        now = time.time()
        sec = int(now)
        usec = int((now - sec) * 1_000_000)
        os.write(self.fd, struct.pack("llHHi", sec, usec, EV_KEY, code, 1 if pressed else 0))
        os.write(self.fd, struct.pack("llHHi", sec, usec, EV_SYN, SYN_REPORT, 0))

    def close(self) -> None:
        import fcntl

        for code, pressed in list(self.state.items()):
            if pressed:
                self.set_key(next(name for name, value in KEY_CODES.items() if value == code), False)
        fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        os.close(self.fd)
