#!/usr/bin/env python3
"""Cabinet frontend: Galaga bezel and animated control panel around MAME."""

from __future__ import annotations

import argparse
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk
import tkinter as tk

ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = ROOT / "Pannel-Assets"
MAME_DIR = ROOT / "emulator" / "mame"
MAME_EXE = MAME_DIR / "mame.exe"
ROMS_DIR = MAME_DIR / "roms"
STAR_TREK_CFG_DIR = MAME_DIR / "cfg-star-trek"

BEZEL_SIZE = (960, 912)
CONTROLS_SIZE = (960, 472)
CREDIT_SIZE = (960, 428)
CONTROLS_CROP_BOTTOM = 27  # transparent scan fringe

# Transparent holes measured from the panel scans.
SCREEN_HOLE = (247, 145, 467, 623)  # x, y, w, h
MOVE_HOLE = (187.1, 240.6, 86.0)  # cx, cy, radius
FIRE_HOLE = (745.1, 250.6, 76.0)
HOME_HOLE = (316.1, 51.1, 26.5)
P1_HOLE = (421.6, 51.2, 26.5)
P2_HOLE = (527.1, 51.1, 26.5)
CREDIT_HOLE = (802.1, 182.6, 58.0)

VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_HOME = 0x24
VK_LCONTROL = 0xA2
VK_LMENU = 0xA4
VK_1 = 0x31
VK_2 = 0x32
VK_SPACE = 0x20
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B

GWL_STYLE = -16
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_CLIPSIBLINGS = 0x04000000
WS_CLIPCHILDREN = 0x02000000
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_POPUP = 0x80000000
SWP_FRAMECHANGED = 0x0020
SWP_NOZORDER = 0x0004
SWP_SHOWWINDOW = 0x0040
HWND_TOP = 0

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.EnumWindows.argtypes = [ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM), wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetClientRect.restype = wintypes.BOOL
user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
user32.SetParent.restype = wintypes.HWND
user32.MoveWindow.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.BOOL]
user32.MoveWindow.restype = wintypes.BOOL
user32.SetFocus.argtypes = [wintypes.HWND]
user32.SetFocus.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_uint,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_uint, ctypes.c_ulong]
user32.keybd_event.restype = None
user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
user32.SystemParametersInfoW.restype = wintypes.BOOL

if ctypes.sizeof(ctypes.c_void_p) == 8:
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_longlong
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_longlong]
    user32.SetWindowLongPtrW.restype = ctypes.c_longlong


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def work_area() -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    SPI_GETWORKAREA = 48
    if user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
        return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def key_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def tap_key(vk: int) -> None:
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, 2, 0)


def set_key(vk: int, pressed: bool) -> None:
    user32.keybd_event(vk, 0, 0 if pressed else 2, 0)


def get_window_style(hwnd: int) -> int:
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        return int(user32.GetWindowLongPtrW(hwnd, GWL_STYLE))
    return int(user32.GetWindowLongW(hwnd, GWL_STYLE))


def set_window_style(hwnd: int, style: int) -> None:
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style)
    else:
        user32.SetWindowLongW(hwnd, GWL_STYLE, style)


def find_mame_window(pid: int) -> int | None:
    found: list[tuple[int, int]] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _lparam):
        proc_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if proc_id.value != pid or not user32.IsWindowVisible(hwnd):
            return True
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
        if area > 80 * 80:
            found.append((area, int(hwnd)))
        return True

    user32.EnumWindows(callback, 0)
    if not found:
        return None
    found.sort(reverse=True)
    return found[0][1]


def load_rgba(path: Path) -> Image.Image:
    if not path.exists():
        raise FileNotFoundError(f"Missing panel scan: {path}")
    return Image.open(path).convert("RGBA")


def circle_bbox(cx: float, cy: float, radius: float) -> tuple[float, float, float, float]:
    return (cx - radius, cy - radius, cx + radius, cy + radius)


def draw_shaded_circle(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    fill: tuple[int, int, int],
    highlight: tuple[int, int, int],
    shade: tuple[int, int, int],
    pressed: bool = False,
) -> None:
    draw.ellipse(circle_bbox(cx, cy + (2 if pressed else 4), radius), fill=shade)
    draw.ellipse(circle_bbox(cx, cy, radius), fill=fill)
    rim = max(2.0, radius * 0.08)
    draw.ellipse(circle_bbox(cx, cy, radius), outline=shade, width=int(rim))
    hx = cx - radius * 0.28
    hy = cy - radius * (0.18 if pressed else 0.32)
    hr = radius * (0.22 if pressed else 0.34)
    draw.ellipse(circle_bbox(hx, hy, hr), fill=highlight)


@dataclass(frozen=True)
class ButtonLook:
    fill: tuple[int, int, int]
    highlight: tuple[int, int, int]
    shade: tuple[int, int, int]
    fill_down: tuple[int, int, int]
    highlight_down: tuple[int, int, int]
    shade_down: tuple[int, int, int]


@dataclass(frozen=True)
class StickLook:
    well: tuple[int, int, int]
    well_inner: tuple[int, int, int]
    shaft: tuple[int, int, int]
    shaft_dark: tuple[int, int, int]
    base: tuple[int, int, int]
    base_dark: tuple[int, int, int]
    ball: tuple[int, int, int]
    ball_highlight: tuple[int, int, int]
    ball_shade: tuple[int, int, int]


@dataclass(frozen=True)
class CabinetSkin:
    name: str
    asset_dir: Path
    bezel_name: str
    controls_name: str
    credit_name: str
    controls_crop_bottom: int
    screen_hole: tuple[int, int, int, int]
    move_hole: tuple[float, float, float]
    fire_hole: tuple[float, float, float]
    home_hole: tuple[float, float, float]
    p1_hole: tuple[float, float, float]
    p2_hole: tuple[float, float, float]
    credit_hole: tuple[float, float, float]
    fire: ButtonLook
    home: ButtonLook
    p1: ButtonLook
    p2: ButtonLook
    credit: ButtonLook
    stick: StickLook


GALAGA_WHITE = ButtonLook(
    (244, 244, 244), (255, 255, 255), (150, 150, 150),
    (206, 206, 206), (230, 230, 230), (120, 120, 120),
)
GALAGA_SKIN = CabinetSkin(
    name="galaga",
    asset_dir=ASSET_DIR,
    bezel_name="bezel-matte.png",
    controls_name="controls-matte.png",
    credit_name="credit-matte.png",
    controls_crop_bottom=CONTROLS_CROP_BOTTOM,
    screen_hole=SCREEN_HOLE,
    move_hole=MOVE_HOLE,
    fire_hole=FIRE_HOLE,
    home_hole=HOME_HOLE,
    p1_hole=P1_HOLE,
    p2_hole=P2_HOLE,
    credit_hole=CREDIT_HOLE,
    fire=ButtonLook(
        (242, 206, 28), (255, 244, 150), (150, 112, 8),
        (196, 158, 16), (230, 200, 80), (110, 80, 6),
    ),
    home=GALAGA_WHITE,
    p1=GALAGA_WHITE,
    p2=GALAGA_WHITE,
    credit=ButtonLook(
        (214, 36, 36), (255, 130, 120), (110, 12, 12),
        (164, 22, 22), (220, 80, 70), (80, 8, 8),
    ),
    stick=StickLook(
        well=(18, 10, 10),
        well_inner=(42, 16, 16),
        shaft=(168, 22, 22),
        shaft_dark=(92, 10, 10),
        base=(120, 16, 16),
        base_dark=(70, 8, 8),
        ball=(214, 28, 28),
        ball_highlight=(255, 120, 110),
        ball_shade=(110, 10, 10),
    ),
)
ECHOES_DIR = ASSET_DIR / "Emulator-Echoes-Panels"
ECHOES_SKIN = CabinetSkin(
    name="echoes",
    asset_dir=ECHOES_DIR,
    bezel_name="bezel.png",
    controls_name="controls.png",
    credit_name="credit.png",
    controls_crop_bottom=0,
    screen_hole=SCREEN_HOLE,
    move_hole=(187.5, 241.0, 89.5),
    fire_hole=(745.5, 251.0, 78.5),
    home_hole=(316.5, 51.5, 28.5),
    p1_hole=(422.0, 51.5, 28.5),
    p2_hole=(527.5, 51.5, 28.5),
    credit_hole=(802.5, 183.0, 60.5),
    fire=ButtonLook(
        (232, 156, 48), (255, 220, 140), (140, 80, 16),
        (188, 118, 28), (230, 180, 90), (110, 60, 10),
    ),
    home=ButtonLook(
        (168, 156, 188), (220, 210, 235), (80, 70, 100),
        (132, 122, 150), (190, 180, 205), (60, 52, 78),
    ),
    p1=ButtonLook(
        (90, 130, 230), (180, 200, 255), (30, 50, 120),
        (64, 98, 190), (140, 170, 230), (22, 38, 96),
    ),
    p2=ButtonLook(
        (232, 140, 64), (255, 200, 140), (140, 70, 20),
        (188, 108, 40), (230, 164, 100), (110, 52, 14),
    ),
    credit=ButtonLook(
        (232, 168, 48), (255, 220, 130), (140, 90, 16),
        (188, 128, 28), (230, 180, 90), (110, 68, 10),
    ),
    stick=StickLook(
        well=(10, 12, 22),
        well_inner=(22, 28, 48),
        shaft=(196, 168, 72),
        shaft_dark=(120, 96, 32),
        base=(168, 140, 56),
        base_dark=(88, 70, 24),
        ball=(214, 176, 64),
        ball_highlight=(255, 230, 150),
        ball_shade=(110, 82, 20),
    ),
)
SKINS = {"galaga": GALAGA_SKIN, "echoes": ECHOES_SKIN}


def render_joystick(size: int, dx: float, dy: float, look: StickLook) -> Image.Image:
    scale = 4
    canvas = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    cx = cy = size * scale / 2
    hole_r = size * scale * 0.48
    draw.ellipse(circle_bbox(cx, cy, hole_r), fill=(*look.well, 255))
    draw.ellipse(circle_bbox(cx, cy, hole_r * 0.90), fill=(*look.well_inner, 255))

    travel = hole_r * 0.36
    bx = cx + dx * travel
    by = cy + dy * travel
    shaft_w = hole_r * 0.16
    draw.line((cx, cy + hole_r * 0.08, bx, by), fill=(*look.shaft_dark, 255), width=int(shaft_w * 1.25))
    draw.line((cx, cy, bx, by), fill=(*look.shaft, 255), width=int(shaft_w))
    draw.ellipse(circle_bbox(cx, cy + hole_r * 0.10, shaft_w * 0.95), fill=(*look.base_dark, 255))
    draw.ellipse(circle_bbox(cx, cy, shaft_w * 0.72), fill=(*look.base, 255))

    ball_r = hole_r * 0.36
    draw_shaded_circle(
        draw,
        bx,
        by,
        ball_r,
        fill=look.ball,
        highlight=look.ball_highlight,
        shade=look.ball_shade,
        pressed=False,
    )
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def render_round_button(
    size: int,
    fill: tuple[int, int, int],
    highlight: tuple[int, int, int],
    shade: tuple[int, int, int],
    pressed: bool,
) -> Image.Image:
    scale = 4
    canvas = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    cx = cy = size * scale / 2
    radius = size * scale * (0.40 if pressed else 0.43)
    cy_draw = cy + (size * scale * 0.035 if pressed else 0)
    draw_shaded_circle(draw, cx, cy_draw, radius, fill, highlight, shade, pressed=pressed)
    if pressed:
        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.ellipse(circle_bbox(cx, cy_draw, radius), fill=(0, 0, 0, 50))
        canvas = Image.alpha_composite(canvas, overlay)
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def _button_pair(size: int, look: ButtonLook) -> tuple[Image.Image, Image.Image]:
    up = render_round_button(size, look.fill, look.highlight, look.shade, False)
    down = render_round_button(size, look.fill_down, look.highlight_down, look.shade_down, True)
    return up, down


class CabinetArt:
    def __init__(self, skin: CabinetSkin = GALAGA_SKIN) -> None:
        self.skin = skin
        self.screen_hole = skin.screen_hole
        self.move_hole = skin.move_hole
        self.fire_hole = skin.fire_hole
        self.home_hole = skin.home_hole
        self.p1_hole = skin.p1_hole
        self.p2_hole = skin.p2_hole
        self.credit_hole = skin.credit_hole
        self.bezel = load_rgba(skin.asset_dir / skin.bezel_name)
        controls = load_rgba(skin.asset_dir / skin.controls_name)
        crop = skin.controls_crop_bottom
        self.controls = controls.crop((0, 0, controls.size[0], controls.size[1] - crop))
        self.credit = load_rgba(skin.asset_dir / skin.credit_name)
        self.controls_y = self.bezel.size[1]
        self.credit_y = self.controls_y + self.controls.size[1]
        self.width = self.bezel.size[0]
        self.height = self.credit_y + self.credit.size[1]
        self.base = self._build_base()
        self.stick_size = int(self.move_hole[2] * 2) - 4
        fire_size = int(self.fire_hole[2] * 2) - 6
        home_size = int(self.home_hole[2] * 2) - 4
        p1_size = int(self.p1_hole[2] * 2) - 4
        p2_size = int(self.p2_hole[2] * 2) - 4
        credit_size = int(self.credit_hole[2] * 2) - 6
        self.fire_up, self.fire_down = _button_pair(fire_size, skin.fire)
        self.home_up, self.home_down = _button_pair(home_size, skin.home)
        self.p1_up, self.p1_down = _button_pair(p1_size, skin.p1)
        self.p2_up, self.p2_down = _button_pair(p2_size, skin.p2)
        self.credit_up, self.credit_down = _button_pair(credit_size, skin.credit)
        self._stick_cache: dict[tuple[int, int], Image.Image] = {}

    def _build_base(self) -> Image.Image:
        canvas = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 255))
        canvas.alpha_composite(self.bezel, (0, 0))
        canvas.alpha_composite(self.controls, (0, self.controls_y))
        canvas.alpha_composite(self.credit, (0, self.credit_y))
        return canvas

    def stick_image(self, dx: float, dy: float) -> Image.Image:
        key = (int(round(dx * 24)), int(round(dy * 24)))
        cached = self._stick_cache.get(key)
        if cached is None:
            cached = render_joystick(self.stick_size, key[0] / 24.0, key[1] / 24.0, self.skin.stick)
            self._stick_cache[key] = cached
        return cached

    def compose(
        self,
        stick: tuple[float, float],
        fire: bool,
        home: bool,
        p1: bool,
        p2: bool,
        credit: bool,
    ) -> Image.Image:
        frame = self.base.copy()
        stick_img = self.stick_image(*stick)
        self._paste_centered(frame, stick_img, self.move_hole[0], self.controls_y + self.move_hole[1])
        self._paste_centered(
            frame,
            self.fire_down if fire else self.fire_up,
            self.fire_hole[0],
            self.controls_y + self.fire_hole[1],
        )
        for pressed, hole, up, down in (
            (home, self.home_hole, self.home_up, self.home_down),
            (p1, self.p1_hole, self.p1_up, self.p1_down),
            (p2, self.p2_hole, self.p2_up, self.p2_down),
        ):
            self._paste_centered(
                frame,
                down if pressed else up,
                hole[0],
                self.controls_y + hole[1],
            )
        self._paste_centered(
            frame,
            self.credit_down if credit else self.credit_up,
            self.credit_hole[0],
            self.credit_y + self.credit_hole[1],
        )
        # Re-apply mattes so circular hole edges clip the widgets.
        frame.alpha_composite(self.controls, (0, self.controls_y))
        frame.alpha_composite(self.credit, (0, self.credit_y))
        # Keep the bezel screen hole clear for the embedded MAME window.
        hole = Image.new("RGBA", (self.screen_hole[2], self.screen_hole[3]), (0, 0, 0, 255))
        frame.paste(hole, (self.screen_hole[0], self.screen_hole[1]))
        frame.alpha_composite(self.bezel, (0, 0))
        return frame.convert("RGB")

    @staticmethod
    def _paste_centered(frame: Image.Image, sprite: Image.Image, cx: float, cy: float) -> None:
        x = int(round(cx - sprite.size[0] / 2))
        y = int(round(cy - sprite.size[1] / 2))
        frame.alpha_composite(sprite, (x, y))


class CabinetApp:
    def __init__(
        self,
        machine: str,
        norotate: bool,
        cart: Path | None = None,
        script: Path | None = None,
        title: str = "Galaga Micro Player",
        letterbox: bool = False,
        dismiss_warning: bool = True,
        skin: CabinetSkin = GALAGA_SKIN,
        rompath: Path | None = None,
        cfg_directory: Path | None = None,
    ) -> None:
        self.machine = machine
        self.norotate = norotate
        self.cart = cart
        self.script = script
        self.letterbox = letterbox
        self.dismiss_warning = dismiss_warning
        self.rompath = rompath if rompath is not None else ROMS_DIR
        self.cfg_directory = cfg_directory
        self.art = CabinetArt(skin)
        self.stick = [0.0, 0.0]
        self.mouse_stick = [0.0, 0.0]
        self.mouse_buttons = {
            "fire": False,
            "home": False,
            "p1": False,
            "p2": False,
            "credit": False,
        }
        self.synth_keys: set[int] = set()
        self.mame: subprocess.Popen | None = None
        self.mame_hwnd: int | None = None
        self.warning_cleared = False
        self.embed_time = 0.0
        self.photo = None
        self.last_state = None

        left, top, right, bottom = work_area()
        work_w = right - left
        work_h = bottom - top
        self.scale = min((work_w - 24) / self.art.width, (work_h - 72) / self.art.height, 1.15)
        self.view_w = max(320, int(round(self.art.width * self.scale)))
        self.view_h = max(480, int(round(self.art.height * self.scale)))

        self.root = tk.Tk()
        self.root.title(title)
        self.root.configure(bg="black")
        self.root.resizable(False, False)
        self.label = tk.Label(self.root, bd=0, highlightthickness=0, bg="black")
        self.label.pack()
        self.label.bind("<ButtonPress-1>", self.on_mouse_down)
        self.label.bind("<B1-Motion>", self.on_mouse_drag)
        self.label.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Escape>", lambda _e: self.close())

        self.redraw(force=True)
        self.root.update_idletasks()
        x = left + max(0, (work_w - self.view_w) // 2)
        y = top + max(0, (work_h - self.view_h - 40) // 2)
        self.root.geometry(f"{self.view_w}x{self.view_h}+{x}+{y}")
        self.root.update()

        parent = self.root.winfo_id()
        set_window_style(parent, get_window_style(parent) | WS_CLIPCHILDREN)
        self.start_mame()
        self.root.after(16, self.tick)

    def start_mame(self) -> None:
        if not MAME_EXE.exists():
            raise FileNotFoundError(f"MAME was not found at {MAME_EXE}")
        args = [
            str(MAME_EXE),
            self.machine,
        ]
        if self.cart is not None:
            args.extend(["-cart", str(self.cart)])
        args.extend(
            [
                "-rompath",
                str(self.rompath),
                "-window",
                "-skip_gameinfo",
                "-nomaximize",
                "-nomouse",
                "-keepaspect" if self.letterbox else "-nokeepaspect",
            ]
        )
        if self.script is not None:
            args.extend(["-autoboot_script", str(self.script), "-autoboot_delay", "0"])
        if self.cfg_directory is not None:
            self.cfg_directory.mkdir(parents=True, exist_ok=True)
            args.extend(["-cfg_directory", str(self.cfg_directory)])
        if self.norotate:
            args.append("-norotate")
        self.mame = subprocess.Popen(args, cwd=str(MAME_DIR))

    def native_point(self, event) -> tuple[float, float]:
        return event.x / self.scale, event.y / self.scale

    def hit_hole(self, x: float, y: float, hole: tuple[float, float, float], y_off: float) -> bool:
        dx = x - hole[0]
        dy = y - (y_off + hole[1])
        return dx * dx + dy * dy <= hole[2] * hole[2]

    def on_mouse_down(self, event) -> None:
        x, y = self.native_point(event)
        if self.hit_hole(x, y, self.art.move_hole, self.art.controls_y):
            self.update_mouse_stick(x, y)
        elif self.hit_hole(x, y, self.art.fire_hole, self.art.controls_y):
            self.mouse_buttons["fire"] = True
        elif self.hit_hole(x, y, self.art.home_hole, self.art.controls_y):
            self.mouse_buttons["home"] = True
        elif self.hit_hole(x, y, self.art.p1_hole, self.art.controls_y):
            self.mouse_buttons["p1"] = True
        elif self.hit_hole(x, y, self.art.p2_hole, self.art.controls_y):
            self.mouse_buttons["p2"] = True
        elif self.hit_hole(x, y, self.art.credit_hole, self.art.credit_y):
            self.mouse_buttons["credit"] = True
        self.sync_synth_keys()
        self.focus_mame()

    def on_mouse_drag(self, event) -> None:
        x, y = self.native_point(event)
        if self.hit_hole(x, y, self.art.move_hole, self.art.controls_y) or any(self.mouse_stick):
            self.update_mouse_stick(x, y)
            self.sync_synth_keys()

    def on_mouse_up(self, _event) -> None:
        self.mouse_stick = [0.0, 0.0]
        for key in self.mouse_buttons:
            self.mouse_buttons[key] = False
        self.sync_synth_keys()
        self.focus_mame()

    def update_mouse_stick(self, x: float, y: float) -> None:
        dx = (x - self.art.move_hole[0]) / (self.art.move_hole[2] * 0.55)
        dy = (y - (self.art.controls_y + self.art.move_hole[1])) / (self.art.move_hole[2] * 0.55)
        mag = max(1.0, (dx * dx + dy * dy) ** 0.5)
        self.mouse_stick = [dx / mag, dy / mag]
        if abs(self.mouse_stick[0]) < 0.28:
            self.mouse_stick[0] = 0.0
        if abs(self.mouse_stick[1]) < 0.28:
            self.mouse_stick[1] = 0.0

    def desired_synth_keys(self) -> set[int]:
        keys: set[int] = set()
        if self.mouse_stick[0] < -0.3:
            keys.add(VK_LEFT)
        if self.mouse_stick[0] > 0.3:
            keys.add(VK_RIGHT)
        if self.mouse_stick[1] < -0.3:
            keys.add(VK_UP)
        if self.mouse_stick[1] > 0.3:
            keys.add(VK_DOWN)
        mapping = {
            "fire": VK_LCONTROL,
            "home": VK_HOME,
            "p1": VK_1,
            "p2": VK_2,
            "credit": VK_LMENU,
        }
        for name, vk in mapping.items():
            if self.mouse_buttons[name]:
                keys.add(vk)
        return keys

    def sync_synth_keys(self) -> None:
        wanted = self.desired_synth_keys()
        for vk in self.synth_keys - wanted:
            set_key(vk, False)
        for vk in wanted - self.synth_keys:
            set_key(vk, True)
        self.synth_keys = wanted

    def current_buttons(self) -> dict[str, bool]:
        return {
            "fire": key_down(VK_LCONTROL) or self.mouse_buttons["fire"],
            "home": key_down(VK_HOME) or key_down(ord("H")) or self.mouse_buttons["home"],
            "p1": key_down(VK_1) or self.mouse_buttons["p1"],
            "p2": key_down(VK_2) or self.mouse_buttons["p2"],
            "credit": key_down(VK_LMENU) or self.mouse_buttons["credit"],
            "left": key_down(VK_LEFT) or self.mouse_stick[0] < -0.3,
            "right": key_down(VK_RIGHT) or self.mouse_stick[0] > 0.3,
            "up": key_down(VK_UP) or self.mouse_stick[1] < -0.3,
            "down": key_down(VK_DOWN) or self.mouse_stick[1] > 0.3,
        }

    def update_stick(self, buttons: dict[str, bool]) -> None:
        target_x = float(buttons["right"]) - float(buttons["left"])
        target_y = float(buttons["down"]) - float(buttons["up"])
        if target_x and target_y:
            target_x *= 0.7071
            target_y *= 0.7071
        self.stick[0] += (target_x - self.stick[0]) * 0.38
        self.stick[1] += (target_y - self.stick[1]) * 0.38
        if abs(self.stick[0]) < 0.01:
            self.stick[0] = 0.0
        if abs(self.stick[1]) < 0.01:
            self.stick[1] = 0.0

    def redraw(self, force: bool = False) -> None:
        buttons = self.current_buttons()
        self.update_stick(buttons)
        state = (
            round(self.stick[0], 3),
            round(self.stick[1], 3),
            buttons["fire"],
            buttons["home"],
            buttons["p1"],
            buttons["p2"],
            buttons["credit"],
        )
        if not force and state == self.last_state:
            return
        self.last_state = state
        frame = self.art.compose(
            (self.stick[0], self.stick[1]),
            buttons["fire"],
            buttons["home"],
            buttons["p1"],
            buttons["p2"],
            buttons["credit"],
        )
        if self.scale != 1.0:
            frame = frame.resize((self.view_w, self.view_h), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(frame)
        self.label.configure(image=self.photo)

    def embed_mame(self) -> None:
        if self.mame is None:
            return
        if self.mame_hwnd and user32.IsWindow(self.mame_hwnd):
            self.place_mame()
            return
        hwnd = find_mame_window(self.mame.pid)
        if not hwnd:
            return
        parent = self.root.winfo_id()
        style = get_window_style(hwnd)
        style &= ~(WS_CAPTION | WS_THICKFRAME | WS_POPUP)
        style |= WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS
        set_window_style(hwnd, style)
        user32.SetParent(hwnd, parent)
        user32.SetWindowPos(hwnd, HWND_TOP, 0, 0, 0, 0, SWP_FRAMECHANGED | SWP_NOZORDER | SWP_SHOWWINDOW)
        self.mame_hwnd = hwnd
        self.embed_time = time.time()
        self.place_mame()
        self.focus_mame()

    def place_mame(self) -> None:
        if not self.mame_hwnd:
            return
        hole_x, hole_y, hole_w, hole_h = self.art.screen_hole
        if self.letterbox:
            # Landscape Star Trek frame inside the vertical cabinet screen hole.
            src_w, src_h = 256.0, 224.0
            fit = min(hole_w / src_w, hole_h / src_h)
            view_w = src_w * fit
            view_h = src_h * fit
            hole_x = hole_x + (hole_w - view_w) / 2
            hole_y = hole_y + (hole_h - view_h) / 2
            hole_w, hole_h = view_w, view_h
        x = int(round(hole_x * self.scale))
        y = int(round(hole_y * self.scale))
        w = int(round(hole_w * self.scale))
        h = int(round(hole_h * self.scale))
        user32.MoveWindow(self.mame_hwnd, x, y, w, h, True)

    def focus_mame(self) -> None:
        user32.SetForegroundWindow(self.root.winfo_id())
        if self.mame_hwnd and user32.IsWindow(self.mame_hwnd):
            user32.SetFocus(self.mame_hwnd)

    def clear_warning(self) -> None:
        if not self.dismiss_warning or self.warning_cleared or not self.mame_hwnd:
            return
        if time.time() - self.embed_time < 1.2:
            return
        self.focus_mame()
        tap_key(VK_RETURN)
        self.warning_cleared = True

    def tick(self) -> None:
        if self.mame is not None and self.mame.poll() is not None:
            self.close()
            return
        self.embed_mame()
        if self.mame_hwnd and not self.warning_cleared:
            self.clear_warning()
        self.redraw()
        self.root.after(16, self.tick)

    def close(self) -> None:
        for vk in list(self.synth_keys):
            set_key(vk, False)
        self.synth_keys.clear()
        if self.mame is not None and self.mame.poll() is None:
            self.mame.terminate()
            try:
                self.mame.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.mame.kill()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def write_preview(path: Path, skin: CabinetSkin = GALAGA_SKIN) -> None:
    art = CabinetArt(skin)
    idle = art.compose((0.0, 0.0), False, False, False, False, False)
    active = art.compose((-0.85, -0.45), True, True, False, True, True)
    sheet = Image.new("RGB", (art.width * 2 + 24, art.height), (12, 12, 12))
    sheet.paste(idle, (0, 0))
    sheet.paste(active, (art.width + 24, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    print(f"Wrote preview {path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Play Galaga firmware in a cabinet bezel.")
    parser.add_argument(
        "--machine",
        default="mygalag",
        choices=("mygalag", "mygalaga", "mygalagb"),
    )
    parser.add_argument("--norotate", action="store_true")
    parser.add_argument("--preview", type=Path, help="Write a still preview and exit")
    parser.add_argument("--cart", type=Path, help="Optional cartridge image")
    parser.add_argument("--script", type=Path, help="MAME Lua autoboot script")
    parser.add_argument("--title", default="Galaga Micro Player")
    parser.add_argument("--letterbox", action="store_true", help="Fit a landscape frame in the screen hole")
    parser.add_argument("--keep-warning", action="store_true", help="Do not auto-dismiss the MAME warning")
    parser.add_argument("--skin", choices=tuple(SKINS), default="galaga", help="Cabinet panel artwork")
    parser.add_argument("--rompath", type=Path, help="MAME ROM directory")
    parser.add_argument("--cfg-directory", type=Path, help="MAME cfg directory")
    return parser.parse_args()


def main() -> int:
    enable_dpi_awareness()
    args = parse_args()
    skin = SKINS[args.skin]
    if args.preview:
        write_preview(args.preview, skin)
        return 0
    cart = args.cart.resolve() if args.cart else None
    script = args.script.resolve() if args.script else None
    rompath = args.rompath.resolve() if args.rompath else None
    cfg_directory = args.cfg_directory.resolve() if args.cfg_directory else None
    if cart is not None and not cart.exists():
        raise FileNotFoundError(f"Cartridge was not found at {cart}")
    if script is not None and not script.exists():
        raise FileNotFoundError(f"MAME script was not found at {script}")
    if rompath is not None and not rompath.exists():
        raise FileNotFoundError(f"ROM path was not found at {rompath}")
    app = CabinetApp(
        args.machine,
        args.norotate,
        cart=cart,
        script=script,
        title=args.title,
        letterbox=args.letterbox,
        dismiss_warning=not args.keep_warning,
        skin=skin,
        rompath=rompath,
        cfg_directory=cfg_directory,
    )
    app.run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Cabinet player failed: {exc}", file=sys.stderr)
        raise
