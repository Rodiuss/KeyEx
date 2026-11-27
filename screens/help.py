"""Экран справки: описание, постановка пальцев, горячие клавиши."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, VerticalScroll
from textual.widgets import Footer, Label, Static

from screens.base import BaseScreen

ABOUT = (
    "PyKeybr-TUI is an adaptive touch-typing trainer.\n"
    "It generates phonetic pseudo-words and focuses on your weakest keys.\n"
    "You start with a small set of letters; new keys unlock once your\n"
    "accuracy stays around 90%. Watch WPM, CPM and accuracy in real time,\n"
    "and track long-term progress on the Statistics screen."
)

FINGERS = (
    "        Left hand                    Right hand\n"
    "    ┌───┬───┬───┬───┐          ┌───┬───┬───┬───┐\n"
    "    │ A │ S │ D │ F │          │ J │ K │ L │ ; │\n"
    "    └───┴───┴───┴───┘          └───┴───┴───┴───┘\n"
    "      ↑   ↑   ↑   ↑              ↑   ↑   ↑   ↑\n"
    "    pinky ring middle index    index middle ring pinky\n"
    "\n"
    "  · F and J have tactile bumps — anchor your index fingers there.\n"
    "  · Both thumbs rest on the Space bar.\n"
    "  · Return your fingers to the home row after every keystroke.\n"
    "  · ЙЦУКЕН home row: Ф Ы В А — Р О Л Д."
)

HOTKEYS = (
    "  Navigation\n"
    "    ↑ / ↓       move through the menu\n"
    "    Enter       select menu item / change setting\n"
    "    Esc         back to the previous screen\n"
    "    q           quit (menu screens)\n"
    "    Ctrl+C      force quit\n"
    "\n"
    "  Practice\n"
    "    any key     type the highlighted character\n"
    "    Backspace   delete the last character\n"
    "    Ctrl+R      restart the session\n"
    "    F2          switch mode (1 / 2 / 3 min, target)"
)


class HelpScreen(BaseScreen):
    CSS = """
    #help-container { width: 100%; height: 100%; align: center middle; }
    #help-scroll {
        width: 84; max-width: 96%;
        height: auto; max-height: 100%;
        padding: 1 2;
    }
    .help-section { margin-bottom: 1; }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        with Center(id="help-container"):
            with VerticalScroll(id="help-scroll"):
                yield Label("Help", classes="title")
                yield Static(ABOUT, classes="help-section")
                yield Label("Finger placement", classes="section-title")
                yield Static(FINGERS, classes="help-section")
                yield Label("Hotkeys", classes="section-title")
                yield Static(HOTKEYS, classes="help-section")
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one("#help-scroll", VerticalScroll).focus()
