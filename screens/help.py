"""Экран справки: опыт использования, постановка пальцев, полная таблица горячих клавиш."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, VerticalScroll
from textual.widgets import Footer, Static

from screens.base import BaseScreen

# Приглушённая палитра: пыльные оттенки близкой светлоты. Плитки несут
# собственный фон, поэтому читаются в тёмной, светлой и контрастной темах.
INK = "#1a1a1d"        # текст на цветной плитке
PINKY = "#b58a8a"      # пыльная роза
RING = "#bfa87e"       # песок
MIDDLE = "#8fb096"     # шалфей
INDEX = "#8ba3b8"      # сталь
THUMB = "#a294b0"      # лаванда
KEY_BG = "#35353c"     # фон клавиши в таблице хоткеев
DIM = "#71717a"

# Осветлённые варианты тех же оттенков — для текста на тёмной плитке
NAV_INK = "#a8bfd0"
PRACTICE_INK = "#a6c4ac"
ANALYSIS_INK = "#d0bb95"

NAV_KEYS = [
    ("↑ / ↓", "Move through the menu"),
    ("Enter", "Open the highlighted item"),
    ("Esc", "Back to the previous screen"),
    ("Q", "Quit from any menu screen"),
    ("Ctrl + C", "Force quit"),
]

PRACTICE_KEYS = [
    ("any key", "Type the highlighted character"),
    ("Backspace", "Step back one character"),
    ("Ctrl + R", "Restart the session"),
    ("F2", "Switch Quick / Target mode"),
]

ANALYSIS_KEYS = [
    ("D", "Statistics: days ↔ sessions"),
    ("Enter", "Settings: cycle the value"),
]


def _cap(label: str, color: str) -> str:
    return f"[bold {INK} on {color}]{label}[/]"


def _keycap(label: str, accent: str) -> str:
    return f"[bold {accent} on {KEY_BG}]{label:^11}[/]"


def _home_row(language: str) -> tuple[str, str, str, str, str]:
    if language == "ru":
        left = [("Ф", PINKY), ("Ы", RING), ("В", MIDDLE), ("А", INDEX), ("П", INDEX)]
        right = [("Р", INDEX), ("О", INDEX), ("Л", MIDDLE), ("Д", RING), ("Ж", PINKY)]
        abbr_left, abbr_right = "pnk rng mid idx idx", "idx idx mid rng pnk"
        layout_note = "Home row shown for ЙЦУКЕН — your current training language."
        bump_note = "А and О carry the tactile bumps. QWERTY is one switch away in Settings."
    else:
        left = [("A", PINKY), ("S", RING), ("D", MIDDLE), ("F", INDEX)]
        right = [("J", INDEX), ("K", MIDDLE), ("L", RING), (";", PINKY)]
        abbr_left, abbr_right = "pnk rng mid idx", "idx mid rng pnk"
        layout_note = "Home row shown for QWERTY — your current training language."
        bump_note = "F and J carry the tactile bumps. ЙЦУКЕН is one switch away in Settings."

    keys_line = (
        " ".join(_cap(f" {key} ", color) for key, color in left)
        + "     "
        + " ".join(_cap(f" {key} ", color) for key, color in right)
    )
    abbr_line = abbr_left + "     " + abbr_right
    row_width = (len(left) * 4 - 1) + 5 + (len(right) * 4 - 1)
    space_line = (
        " " * max(0, (row_width - 15) // 2)
        + _cap("     space     ", THUMB)
        + "  thumbs"
    )
    return keys_line, abbr_line, space_line, layout_note, bump_note


LEGEND = "  ".join(
    f"[on {color}]  [/] {name}"
    for name, color in (
        ("pinky", PINKY), ("ring", RING), ("middle", MIDDLE),
        ("index", INDEX), ("thumb", THUMB),
    )
)

LOOP = (
    "The loop:  "
    + _cap(" type ", INDEX)
    + f" [{DIM}]→[/] "
    + _cap(" measure ", RING)
    + f" [{DIM}]→[/] "
    + _cap(" adapt ", MIDDLE)
)


class HelpScreen(BaseScreen):
    CSS = """
    #help-container { width: 100%; height: 100%; align: center middle; }
    #help-scroll {
        width: 88; max-width: 96%;
        height: auto; max-height: 100%;
        padding: 1 3;
        scrollbar-background: #35353c;
        scrollbar-background-hover: #3f3f46;
        scrollbar-color: #5c5c66;
        scrollbar-color-hover: #7c7c88;
        scrollbar-color-active: #8fb096;
        scrollbar-corner-color: #35353c;
        scrollbar-size-vertical: 1;
    }

    .help-sub { width: 100%; text-align: center; margin-bottom: 1; }
    .help-h { margin-top: 1; }
    .help-p { width: 100%; height: auto; margin-bottom: 1; }
    .help-line { width: 100%; height: auto; }
    .help-note { width: 100%; height: auto; }
    .help-legend { width: 100%; height: auto; margin-bottom: 1; }

    .hk-group { width: 100%; height: 1; margin-top: 1; }
    .hk-row { width: 100%; height: 1; }
    .hk-key { width: 13; height: 1; }
    .hk-desc { width: 1fr; height: 1; }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        keys_line, abbr_line, space_line, layout_note, bump_note = _home_row(
            self.app.settings["language"]
        )

        with Center(id="help-container"):
            with VerticalScroll(id="help-scroll"):
                yield Static("Help", classes="title")
                yield Static(
                    "Touch typing, explained in one screen",
                    classes="help-sub text-muted",
                )

                yield Static(
                    f"[on {MIDDLE}] [/]  Getting started",
                    classes="section-title help-h",
                )
                yield Static(
                    "Pseudo-words are pronounceable but meaningless, built only from "
                    "the letters you have unlocked. You cannot guess them — you read "
                    "and type, and that is what builds muscle memory.",
                    classes="help-p",
                )
                yield Static(LOOP, classes="help-p text-muted")
                yield Static(
                    "A clean hit raises a key's confidence; a miss drops it sharply "
                    "and brings that key back more often. Clear your threshold on "
                    "every unlocked key and the next letter opens — most frequent first.",
                    classes="help-p",
                )
                yield Static(
                    "Everything stays on this machine: sessions, key weights, settings.",
                    classes="help-p text-muted",
                )

                yield Static(
                    f"[on {RING}] [/]  Finger placement",
                    classes="section-title help-h",
                )
                yield Static(keys_line, classes="help-line")
                yield Static(abbr_line, classes="help-line text-muted")
                yield Static(space_line, classes="help-legend text-muted")
                yield Static(LEGEND, classes="help-legend text-muted")
                yield Static(f"· {bump_note}", classes="help-note")
                yield Static(
                    "· Return every finger to the home row after each keystroke.",
                    classes="help-note",
                )
                yield Static(f"· {layout_note}", classes="help-note text-muted")

                yield Static(
                    f"[on {INDEX}] [/]  Hotkeys",
                    classes="section-title help-h",
                )
                yield Static("Navigation", classes="hk-group text-muted")
                for label, description in NAV_KEYS:
                    with Horizontal(classes="hk-row"):
                        yield Static(_keycap(label, NAV_INK), classes="hk-key")
                        yield Static(description, classes="hk-desc text-muted")
                yield Static("Practice", classes="hk-group text-muted")
                for label, description in PRACTICE_KEYS:
                    with Horizontal(classes="hk-row"):
                        yield Static(_keycap(label, PRACTICE_INK), classes="hk-key")
                        yield Static(description, classes="hk-desc text-muted")
                yield Static("Statistics & settings", classes="hk-group text-muted")
                for label, description in ANALYSIS_KEYS:
                    with Horizontal(classes="hk-row"):
                        yield Static(_keycap(label, ANALYSIS_INK), classes="hk-key")
                        yield Static(description, classes="hk-desc text-muted")
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#help-scroll", VerticalScroll).focus()
