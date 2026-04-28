from __future__ import annotations

import logging
from typing import Callable

from PIL import Image, ImageDraw, ImageFont
from pystray import Icon, Menu, MenuItem

from zhtype.state import AppState

log = logging.getLogger("zhtype.tray")

_ICON_SIZE = 64
_ICON_BG = (24, 24, 24)
_ICON_FG = (240, 240, 240)
_ICON_GLYPH = "中"
# Try Chinese-capable fonts present on stock Windows. PIL falls back to a
# bitmap default if all are missing — ugly but not fatal; the menu still works.
_FONT_CANDIDATES = ("msyh.ttc", "simhei.ttf", "simsun.ttc", "DengXian.ttf")


def _load_glyph_font(size: int) -> ImageFont.ImageFont:
    for name in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    log.warning("no CJK font found; tray icon will use bitmap default")
    return ImageFont.load_default()


def _make_icon_image() -> Image.Image:
    img = Image.new("RGB", (_ICON_SIZE, _ICON_SIZE), _ICON_BG)
    draw = ImageDraw.Draw(img)
    font = _load_glyph_font(int(_ICON_SIZE * 0.72))
    bbox = draw.textbbox((0, 0), _ICON_GLYPH, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(
        ((_ICON_SIZE - w) / 2 - bbox[0], (_ICON_SIZE - h) / 2 - bbox[1]),
        _ICON_GLYPH, fill=_ICON_FG, font=font,
    )
    return img


def build_tray(
    state: AppState,
    *,
    on_toggle: Callable[[], None],
    on_quit: Callable[[], None],
) -> Icon:
    """Build the system-tray Icon. Caller runs icon.run() on the main thread.

    Menu labels are callables, so they re-evaluate every time the user opens
    the menu — this keeps the displayed ON/OFF and the language radio in
    sync with state changes that come from outside the tray (Ctrl+Alt+Z
    hotkey, etc.) without needing explicit refresh calls.
    """
    image = _make_icon_image()

    def status_text(item):
        return f"ZhType: {'ON' if state.enabled else 'OFF'}  ·  {state.target_lang.upper()}"

    def menu_toggle(icon, item):
        on_toggle()
        # Force redraw so the toggle's own label flips immediately, even
        # though the user typically closes the menu after clicking.
        icon.update_menu()

    def make_lang_handler(lang: str):
        def handler(icon, item):
            state.set_target_lang(lang)
            log.info("tray: target_lang -> %s", lang)
            icon.update_menu()
        return handler

    def lang_checked(lang: str):
        def fn(item):
            return state.target_lang == lang
        return fn

    def menu_quit(icon, item):
        log.info("tray: quit clicked")
        on_quit()
        icon.stop()

    menu = Menu(
        # default=True → left-click on the tray icon fires this directly.
        MenuItem(status_text, menu_toggle, default=True),
        Menu.SEPARATOR,
        MenuItem(
            "English", make_lang_handler("en"),
            checked=lang_checked("en"), radio=True,
        ),
        MenuItem(
            "Français (Québec)", make_lang_handler("fr"),
            checked=lang_checked("fr"), radio=True,
        ),
        Menu.SEPARATOR,
        MenuItem("Quit", menu_quit),
    )

    icon = Icon(
        "ZhType",
        image,
        title="ZhType — 中→EN/FR",
        menu=menu,
    )
    return icon
