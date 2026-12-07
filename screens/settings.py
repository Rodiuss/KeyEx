"""Экран настроек: язык, клавиатура, тема и требования к набору."""

from dataclasses import dataclass

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Middle, Vertical
from textual.widgets import Footer, Label, ListView

from screens.base import BaseScreen
from widgets import CustomListView, MenuItem


@dataclass(frozen=True)
class Option:
    key: str
    title: str
    values: list
    labels: dict


class SettingsScreen(BaseScreen):
    CSS = """
    #settings-container { width: 100%; height: 100%; align: center middle; }
    #settings-wrapper { width: auto; height: auto; }
    #settings-list { width: 48; }
    .settings-hint { width: 100%; text-align: center; margin-top: 1; }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("enter", "select", "Change"),
        Binding("q", "app.quit", "Quit"),
    ]

    OPTIONS = [
        Option("language", "Language", ["en", "ru"],
               {"en": "English", "ru": "Русский"}),
        Option("show_keyboard", "Keyboard", [True, False],
               {True: "Shown", False: "Hidden"}),
        Option("theme", "Theme", ["dark", "light", "contrast"],
               {"dark": "Dark", "light": "Light", "contrast": "High contrast"}),
        Option("session_minutes", "Quick session", [1, 2, 3],
               {1: "1 min", 2: "2 min", 3: "3 min"}),
        Option("target_accuracy", "Target accuracy", [85, 90, 95],
               {85: "85%", 90: "90%", 95: "95%"}),
        Option("unlock_threshold", "Unlock at", [80, 85, 90, 95],
               {80: "80%", 85: "85%", 90: "90%", 95: "95%"}),
        Option("min_chars", "Target length", [60, 120, 200],
               {60: "60 chars", 120: "120 chars", 200: "200 chars"}),
    ]

    def compose(self) -> ComposeResult:
        with Center(id="settings-container"):
            with Middle():
                with Vertical(id="settings-wrapper"):
                    yield Label("Settings", classes="title")
                    with CustomListView(id="settings-list"):
                        for option in self.OPTIONS:
                            current = self.app.settings[option.key]
                            yield MenuItem(self._caption(option, current), option.key)
                    yield Label(
                        "Enter — change value · Esc — back",
                        classes="text-muted settings-hint",
                    )
                    yield Label(
                        "Requirements apply to the next session",
                        classes="text-muted settings-hint",
                    )
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one(CustomListView).focus()

    @staticmethod
    def _caption(option: Option, value) -> str:
        return f"{option.title}: {option.labels.get(value, value)}"

    def action_select(self) -> None:
        self.query_one(CustomListView).action_select()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if not isinstance(item, MenuItem):
            return
        for option in self.OPTIONS:
            if option.key != item.action_key:
                continue
            current = self.app.settings[option.key]
            try:
                index = option.values.index(current)
            except ValueError:
                index = -1
            new_value = option.values[(index + 1) % len(option.values)]
            self.app.settings[option.key] = new_value
            self.app.save_settings()
            item.set_text(self._caption(option, new_value))
            if option.key == "theme":
                self.app.apply_theme()
            self.app.notify(f"{option.title}: {option.labels.get(new_value, new_value)}")
