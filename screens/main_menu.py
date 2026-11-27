"""Главный экран (Dashboard / меню)."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Middle, Vertical
from textual.widgets import Footer, Label, ListView

from screens.base import BaseScreen
from screens.help import HelpScreen
from screens.practice import PracticeScreen
from screens.settings import SettingsScreen
from screens.statistics import StatisticsScreen
from widgets import CustomListView, MenuItem


class MainMenuScreen(BaseScreen):
    CSS = """
    #main-container { width: 100%; height: 100%; align: center middle; }
    #content-wrapper { width: auto; height: auto; align: center middle; }
    """

    BINDINGS = [
        Binding("up", "cursor_up", "Navigate", show=False),
        Binding("down", "cursor_down", "Navigate", show=False),
        Binding("enter", "select", "Select"),
        Binding("q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        with Center(id="main-container"):
            with Middle():
                with Vertical(id="content-wrapper"):
                    yield Label("Welcome to PyKeybr!", classes="title")
                    yield Label(
                        "Master your keyboard with adaptive practice",
                        classes="subtitle",
                    )
                    with Center():
                        with CustomListView():
                            yield MenuItem("Start Practice", "start")
                            yield MenuItem("View Statistics", "stats")
                            yield MenuItem("Help", "help")
                            yield MenuItem("Settings", "settings")
                            yield MenuItem("Quit", "quit")
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one(CustomListView).focus()

    def action_cursor_up(self) -> None:
        self.query_one(CustomListView).action_cursor_up()

    def action_cursor_down(self) -> None:
        self.query_one(CustomListView).action_cursor_down()

    def action_select(self) -> None:
        self.query_one(CustomListView).action_select()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if not isinstance(item, MenuItem):
            return
        match item.action_key:
            case "start":
                self.app.push_screen(PracticeScreen())
            case "stats":
                self.app.push_screen(StatisticsScreen())
            case "help":
                self.app.push_screen(HelpScreen())
            case "settings":
                self.app.push_screen(SettingsScreen())
            case "quit":
                self.app.exit()
