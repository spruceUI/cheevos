"""The bottom-bar hook against a stand-in PyUI: which hints PyUI gets, and where the status goes."""

import enum
import sys
import types
from dataclasses import dataclass
from pathlib import Path

import pytest

from cheevos.ui.pyui import status_bar, text
from cheevos.ui.pyui.bar_layout import HINTS_LEFT
from cheevos.ui.pyui.buttons import Button
from cheevos.ui.pyui.status_bar import BarStatus, Verb
from cheevos.ui.pyui.views import Layout, with_standard_hints

WIDTH = 640
CHAR = 10  # every character is 10 px wide in every font here
ICON = 26  # every button icon is 26 px wide


ControllerInput = enum.Enum("ControllerInput", [button.value for button in Button])


@dataclass(frozen=True)
class BottomBarHint:
    button: object
    label: str


class Theme:
    mode = "Contextual"  # "Off", "On" or "Contextual"
    icons = frozenset({"A", "B", "X", "Y", "START", "SELECT", "MENU"})  # SPRUCE's context-*

    @classmethod
    def show_bottom_bar(cls):
        return True

    @classmethod
    def show_bottom_bar_buttons(cls):
        return cls.mode != "Off"

    @classmethod
    def context_buttons_enabled(cls):
        return cls.mode == "Contextual"

    @classmethod
    def context_icon(cls, button):
        return f"context-{button.name.lower()}.png" if button.name in cls.icons else None

    @staticmethod
    def confirm_icon():
        return "icon-A-54.png"

    @staticmethod
    def back_icon():
        return "icon-B-54.png"

    @staticmethod
    def confirm_text():
        return "Okay"

    @staticmethod
    def back_text():
        return "Back"

    @staticmethod
    def text_color(_font):
        return (255, 255, 255)


def render_bottom_bar(
    bottom_bar_text=None, render_bottom_bar_icons_and_images=True, bottom_bar_hints=None
):
    Display.drawn += (("pyui", bottom_bar_text, bottom_bar_hints),)


FontPurpose = enum.Enum(
    "FontPurpose",
    "BOTTOM_BAR_HINT LIST_TOTAL LIST_INDEX DESCRIPTIVE_LIST_TITLE DESCRIPTIVE_LIST_DESCRIPTION",
)


class Display:
    bg_canvas = None
    drawn: tuple = ()
    bottom_bar = types.SimpleNamespace(
        render_bottom_bar=render_bottom_bar, get_bottom_bar_height=lambda: 60
    )

    @staticmethod
    def get_bottom_bar_height():
        return 60

    @staticmethod
    def get_image_dimensions(path):
        return (ICON, ICON)

    @staticmethod
    def get_text_dimensions(_purpose, value):
        return (CHAR * len(value), 20)

    @staticmethod
    def get_text_width_from_glyphs(_purpose, value):
        return CHAR * len(value)

    @staticmethod
    def count_chars_that_fit(_purpose, _value, room):
        return max(room // CHAR, 0)

    @staticmethod
    def get_font_baseline_offset(_purpose):
        return 6

    @staticmethod
    def render_image(path, x, y, mode):
        Display.drawn += (("image", path, x),)

    @staticmethod
    def render_text(value, x, *_args, **_kwargs):
        Display.drawn += (("text", value, x),)


class Language:
    @staticmethod
    def label(key, default):
        return {"openText": "Open", "backText": "Back"}.get(key, default)


@pytest.fixture(autouse=True)
def pyui(monkeypatch):
    """Install the stand-in PyUI modules and a fresh bar."""
    device = types.SimpleNamespace(screen_width=lambda: WIDTH, screen_height=lambda: 480)
    modules = {
        "controller.controller_inputs": types.SimpleNamespace(ControllerInput=ControllerInput),
        "menus.common.bottom_bar": types.SimpleNamespace(BottomBarHint=BottomBarHint),
        "menus.language.language": types.SimpleNamespace(Language=Language),
        "themes.theme": types.SimpleNamespace(Theme=Theme),
        "display.display": types.SimpleNamespace(Display=Display),
        "display.font_purpose": types.SimpleNamespace(FontPurpose=FontPurpose),
        "display.render_mode": types.SimpleNamespace(
            RenderMode=types.SimpleNamespace(BOTTOM_LEFT_ALIGNED=0)
        ),
        "devices.device": types.SimpleNamespace(
            Device=types.SimpleNamespace(get_device=lambda: device)
        ),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(text, "_glyphs", {})
    monkeypatch.setattr(Theme, "mode", "Contextual")
    monkeypatch.setattr(Display, "bg_canvas", None)
    monkeypatch.setattr(Display, "drawn", ())


SYNCED = BarStatus("Synced", Path("check.png"), action="Sync")


def bar(status=None):
    return status_bar._Bar(lambda detailed: status, lambda: None)


def labels(frame):
    return [(hint.button.name, hint.label) for hint in frame.hints]


def test_pyui_gets_the_screens_hints_then_start():
    shown = bar(SYNCED)
    shown.hints = ((Button.A, Verb.OPEN), (Button.B, Verb.BACK))
    frame = shown.frame(covered=False)
    assert labels(frame) == [("A", "Open"), ("B", "Back"), ("START", "Sync")]
    # each hint: icon, a space (10 px here), label, three spaces
    hints_end = HINTS_LEFT + (ICON + 10 + 40 + 30) * 2 + (ICON + 10 + 40 + 30)
    assert frame.placement.icon_x == hints_end
    assert frame.placement.text == "Synced"


def test_start_follows_a_and_b():
    shown = bar(BarStatus("", action="Refresh game"))  # a game opened from Spruce's menu
    shown.hints = ((Button.A, Verb.OPEN), (Button.B, Verb.BACK), (Button.Y, "Filter"))
    assert [name for name, _ in labels(shown.frame(covered=False))] == ["A", "B", "START", "Y"]


def test_a_button_without_an_icon_is_named():
    shown = bar()
    shown.hints = ((Button.START, "Done"), (Button.L1, "Shift"))
    assert labels(shown.frame(covered=False)) == [("START", "Done"), ("L1", "L1: Shift")]


def test_on_mode_keeps_pyuis_own_hints_and_starts_after_them(monkeypatch):
    monkeypatch.setattr(Theme, "mode", "On")
    shown = bar(SYNCED)
    shown.hints = ((Button.Y, "Filter"),)
    frame = shown.frame(covered=False)
    assert frame.hints is None
    # 5 + icon + 5, "Okay" + 5, icon + 5, "Back" + 5, then a 12 px gap
    assert frame.placement.icon_x == 5 + ICON + 5 + 40 + 5 + ICON + 5 + 40 + 5 + 12


def test_off_mode_shows_the_status_alone(monkeypatch):
    monkeypatch.setattr(Theme, "mode", "Off")
    shown = bar(SYNCED)
    shown.hints = ((Button.Y, "Filter"),)
    frame = shown.frame(covered=False)
    assert frame.hints is None
    assert frame.placement.icon_x == HINTS_LEFT


def test_popups_and_the_keyboard_get_hints_but_no_status():
    shown = bar(SYNCED)
    shown.hints = ((Button.A, Verb.SELECT), (Button.B, Verb.CLOSE))
    covered = shown.frame(covered=True)
    assert labels(covered) == [("A", "Select"), ("B", "Close")]
    assert covered.status is None
    with status_bar_installed(shown), status_bar.hidden():
        assert shown.frame(covered=False).status is None


def test_only_lists_keep_room_for_the_index():
    # Hints take 116 px each (the last one 96), so the fifth label ends at x = 550.
    shown = bar()
    shown.hints = (*((Button.X, "x" * 5) for _ in range(4)), (Button.Y, "y" * 3))
    assert len(shown.frame(covered=False).hints) == 5  # anything up to 640 - 10
    shown.index = lambda: (12, False)  # and "12/12" (50 px) after a 12 px gap
    assert len(shown.frame(covered=False).hints) == 5
    shown.index = lambda: (12, True)  # and the letter "W" (10 px) after 10 px: up to 548
    assert len(shown.frame(covered=False).hints) == 4


def test_the_index_is_measured_in_pyuis_two_fonts(monkeypatch):
    # PyUI draws "12/" in the index font and "12" in the total font; here the index font is
    # twice as wide, so the index takes 20 + 60 px and the fifth label (ending at 550) can't stay.
    def dimensions(purpose, value):
        return ((2 if purpose.name == "LIST_INDEX" else 1) * CHAR * len(value), 20)

    monkeypatch.setattr(Display, "get_text_dimensions", dimensions)
    shown = bar()
    shown.hints = (*((Button.X, "x" * 5) for _ in range(4)), (Button.Y, "y" * 3))
    shown.index = lambda: (12, False)
    assert len(shown.frame(covered=False).hints) == 4


def test_pyuis_messages_draw_no_buttons_so_the_status_starts_at_the_left():
    shown = bar(BarStatus("Synced", None))
    shown.hints = ((Button.A, Verb.OPEN), (Button.B, Verb.BACK))
    frame = shown.frame(covered=False, buttons=False)
    assert frame.hints is None
    assert frame.placement.text_x == HINTS_LEFT
    with status_bar_installed(shown):
        Display.bottom_bar.render_bottom_bar(None, False)
    pyui, status = Display.drawn
    assert pyui == ("pyui", None, None)  # no hints handed over
    assert status == ("text", "Synced", HINTS_LEFT)


def test_start_gives_the_screen_its_hints_back():
    # Start can open key entry, whose pages set hints of their own while the list waits.
    shown = status_bar._Bar(lambda detailed: None, lambda: status_bar.set_hints([(Button.A, "OK")]))
    list_hints = ((Button.A, Verb.OPEN), (Button.B, Verb.BACK))
    shown.hints, shown.index = list_hints, lambda: (5, False)
    index = shown.index
    with status_bar_installed(shown):
        assert status_bar.press_start()
    assert (shown.hints, shown.index) == (list_hints, index)


def test_the_hook_hands_over_hints_and_draws_the_status_after_pyui():
    shown = bar(BarStatus("Synced", None))
    shown.hints = ((Button.A, Verb.OPEN),)
    with status_bar_installed(shown):
        Display.bottom_bar.render_bottom_bar("", bottom_bar_hints=None)
        Display.bottom_bar.render_bottom_bar(None)
    own_text, ours, status = Display.drawn
    assert own_text == ("pyui", "", None)  # PyUI's own bar text: left alone
    assert ours[0] == "pyui"
    assert [hint.label for hint in ours[2]] == ["Open"]
    assert status[:2] == ("text", "Synced")


class status_bar_installed:  # noqa: N801 — reads like the context manager it wraps
    """Install a prepared bar as the session would."""

    def __init__(self, shown):
        self.shown = shown

    def __enter__(self):
        self.original = Display.bottom_bar.render_bottom_bar
        status_bar._bar = self.shown
        Display.bottom_bar.render_bottom_bar = status_bar._wrap_render(self.shown, self.original)

    def __exit__(self, *exc):
        Display.bottom_bar.render_bottom_bar = self.original
        status_bar._bar = None


def test_lists_and_popups_put_pyuis_a_and_b_first():
    own = [(Button.Y, "Filter"), (Button.SELECT, "Details")]
    assert with_standard_hints(Layout.LIST, own) == [
        (Button.A, Verb.OPEN),
        (Button.B, Verb.BACK),
        *own,
    ]
    assert with_standard_hints(Layout.POPUP, []) == [
        (Button.A, Verb.SELECT),
        (Button.B, Verb.CLOSE),
    ]
    # A screen's own A keeps its place: settings rows act ("Select"), they don't open
    assert with_standard_hints(Layout.LIST, [(Button.A, Verb.SELECT)]) == [
        (Button.A, Verb.SELECT),
        (Button.B, Verb.BACK),
    ]
