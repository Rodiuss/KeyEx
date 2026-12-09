"""Экран настроек: язык, сложность, видимость клавиатуры, тема (хранение в sqlite3)."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Middle, Vertical
from textual.widgets import Footer, Label, ListView

from core.difficulty import DIFFICULTIES, DIFFICULTY_ORDER
from screens.base import BaseScreen
from widgets import CustomListView, MenuItem


class SettingsScreen(BaseScreen):
    CSS = """
    #settings-container { width: 100%; height: 100%; align: center middle; }
    #settings-wrapper { width: auto; height: auto; }
    #settings-list { width: 48; }
    #settings-hint { width: 100%; text-align: center; margin-top: 1; }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("enter", "select", "Change"),
        Binding("q", "app.quit", "Quit"),
    ]

    # (key в settings, подпись, допустимые значения, отображаемые имена)
    OPTIONS = [
        ("language", "Language", ["en", "ru"],
         {"en": "English", "ru": "Русский"}),
        ("difficulty", "Difficulty", list(DIFFICULTY_ORDER),
         {name: DIFFICULTIES[name].title for name in DIFFICULTY_ORDER}),
        ("show_keyboard", "Keyboard", [True, False],
         {True: "Shown", False: "Hidden"}),
        ("theme", "Theme", ["dark", "light", "contrast"],
         {"dark": "Dark", "light": "Light", "contrast": "High contrast"}),
    ]

    def compose(self) -> ComposeResult:
        with Center(id="settings-container"):
            with Middle():
                with Vertical(id="settings-wrapper"):
                    yield Label("Settings", classes="title")
                    with CustomListView(id="settings-list"):
                        for key, title, values, names in self.OPTIONS:
                            current = self.app.settings[key]
                            yield MenuItem(f"{title}: {names[current]}", key)
                    yield Label(
                        "Enter — change value · Esc — back",
                        id="settings-hint", classes="text-muted",
                    )
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        self.query_one(CustomListView).focus()

    def action_select(self) -> None:
        self.query_one(CustomListView).action_select()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if not isinstance(item, MenuItem):
            return
        for key, title, values, names in self.OPTIONS:
            if key != item.action_key:
                continue
            current = self.app.settings[key]
            new_value = values[(values.index(current) + 1) % len(values)]
            self.app.settings[key] = new_value
            self.app.storage.save_setting(key, new_value)   # персистентность (неделя 7)
            item.set_text(f"{title}: {names[new_value]}")
            if key == "theme":
                self.app.apply_theme()
            if key == "difficulty":
                # обновляем пороги у уже созданных движков (прогресс не сбрасывается)
                for language in ("en", "ru"):
                    self.app.engine_for(language)
                self.app.notify(
                    f"{names[new_value]} · progress kept",
                    title="Difficulty",
                )
            else:
                self.app.notify(f"{title}: {names[new_value]}")
