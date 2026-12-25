"""Active-low cabinet buttons with internal pull-ups."""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class Button:
    name: str
    gpio: int
    stable: bool = False
    raw: bool = False
    changed_at: float = 0.0


class GpioPad:
    def __init__(self, pins: dict[str, int], debounce_ms: int) -> None:
        self.debounce = debounce_ms / 1000.0
        self.buttons = {name: Button(name, gpio) for name, gpio in pins.items()}
        self._chip = None
        self._lines = {}
        self._open()

    def _open(self) -> None:
        try:
            import lgpio
        except ImportError as exc:
            raise RuntimeError("python3-lgpio is required on the Raspberry Pi") from exc
        self._lgpio = lgpio
        self._chip = lgpio.gpiochip_open(0)
        for button in self.buttons.values():
            lgpio.gpio_claim_input(self._chip, button.gpio, lgpio.SET_PULL_UP)

    def close(self) -> None:
        if self._chip is not None:
            self._lgpio.gpiochip_close(self._chip)
            self._chip = None

    def poll(self) -> dict[str, bool]:
        now = time.monotonic()
        pressed = {}
        for button in self.buttons.values():
            level = self._lgpio.gpio_read(self._chip, button.gpio)
            raw = level == 0
            if raw != button.raw:
                button.raw = raw
                button.changed_at = now
            if raw != button.stable and (now - button.changed_at) >= self.debounce:
                button.stable = raw
            pressed[button.name] = button.stable
        return pressed
