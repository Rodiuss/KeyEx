"""PyKeybr-TUI — адаптивный клавиатурный тренажёр в текстовом интерфейсе."""

import atexit

from textual.app import App

from core.storage import Storage
from screens import MainMenuScreen

DEFAULT_SETTINGS = {
    "language": "en",          # en | ru
    "show_keyboard": True,     # видимость клавиатуры на тренировке
    "theme": "dark",           # dark | light | contrast
    "session_minutes": 2,      # длительность «Быстрой тренировки»
    "target_accuracy": 90,     # цель по точности для «Целевой тренировки», %
    "unlock_threshold": 90,    # порог разблокировки новой клавиши, %
    "min_chars": 120,          # минимум символов перед проверкой цели
}

_NUMERIC_LIMITS = {
    "session_minutes": (1, 10),
    "target_accuracy": (50, 100),
    "unlock_threshold": (50, 100),
    "min_chars": (20, 1000),
}


class PyKeybrApp(App):
    """Корневое приложение: глобальные стили, темы, настройки, хранилище."""

    CSS = """
    /* ---------- Базовая (тёмная) тема ---------- */
    Screen {
        background: #333333;
        color: #d3d3d3;
    }
    Screen.theme-light { background: #f4f4f5; color: #18181b; }
    Screen.theme-contrast { background: #000000; color: #ffffff; }

    .title {
        text-style: bold;
        color: #ffffff;
        padding-bottom: 1;
        text-align: center;
        width: 100%;
    }
    .subtitle {
        color: #a0a0a0;
        padding-bottom: 2;
        text-align: center;
        width: 100%;
    }
    .section-title { text-style: bold; color: #e5e7eb; margin-bottom: 1; }
    .text-muted { color: #9ca3af; }

    Screen.theme-light .title,
    Screen.theme-light .section-title { color: #111827; }
    Screen.theme-light .subtitle,
    Screen.theme-light .text-muted { color: #52525b; }
    Screen.theme-contrast .title,
    Screen.theme-contrast .section-title,
    Screen.theme-contrast .subtitle { color: #ffffff; }
    Screen.theme-contrast .text-muted { color: #d4d4d4; }

    /* ---------- Меню ---------- */
    ListView {
        width: 40;
        height: auto;
        background: transparent;
        border: none;
        align: center middle;
    }
    ListItem { padding: 0 1; color: #a8a8a8; background: transparent; }
    ListView > ListItem.--highlight,
    ListView:focus > ListItem.--highlight { background: #3a4250; color: #c0c8d4; }
    MenuItem > Label { background: transparent; }

    Screen.theme-light ListItem { color: #3f3f46; }
    Screen.theme-light ListView > ListItem.--highlight,
    Screen.theme-light ListView:focus > ListItem.--highlight {
        background: #d4d4d8; color: #111827;
    }
    Screen.theme-contrast ListItem { color: #ffffff; }
    Screen.theme-contrast ListView > ListItem.--highlight,
    Screen.theme-contrast ListView:focus > ListItem.--highlight {
        background: #ffff00; color: #000000;
    }

    /* ---------- Панели ---------- */
    #right-col, #help-scroll { background: #2a2a2a; border: round #444444; }
    Screen.theme-light #right-col,
    Screen.theme-light #help-scroll { background: #e4e4e7; border: round #a1a1aa; }
    Screen.theme-contrast #right-col,
    Screen.theme-contrast #help-scroll { background: #000000; border: round #ffffff; }

    Footer { background: #2d2d2d; color: #808080; }
    Screen.theme-light Footer { background: #d4d4d8; color: #3f3f46; }
    Screen.theme-contrast Footer { background: #000000; color: #ffff00; }
    """

    def __init__(self, storage: Storage | None = None) -> None:
        super().__init__()
        self.storage = storage if storage is not None else Storage()
        self.settings = dict(DEFAULT_SETTINGS)
        self._merge_saved_settings(self.storage.load_settings())
        atexit.register(self.storage.close)

    def _merge_saved_settings(self, saved: dict) -> None:
        """Принимаем только известные ключи с корректным типом и диапазоном."""
        for key, default in DEFAULT_SETTINGS.items():
            if key not in saved:
                continue
            value = saved[key]
            if type(value) is not type(default):
                continue
            if key in _NUMERIC_LIMITS:
                low, high = _NUMERIC_LIMITS[key]
                value = max(low, min(high, value))
            self.settings[key] = value

    def save_settings(self) -> None:
        self.storage.save_settings(self.settings)

    def on_mount(self) -> None:
        self.push_screen(MainMenuScreen())
        if self.storage.error:
            self.notify(
                "Progress will not be saved: storage unavailable",
                title="Storage warning",
                severity="warning",
            )

    def apply_theme(self) -> None:
        """Переприменить тему ко всем экранам в стеке."""
        theme_class = f"theme-{self.settings['theme']}"
        for screen in self.screen_stack:
            screen.remove_class("theme-dark", "theme-light", "theme-contrast")
            screen.add_class(theme_class)


if __name__ == "__main__":
    PyKeybrApp().run()
