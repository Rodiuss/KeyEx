"""PyKeybr-TUI — адаптивный клавиатурный тренажёр в текстовом интерфейсе."""

import atexit

from textual.app import App

from core.adaptive import AdaptiveEngine
from core.difficulty import Difficulty, get_difficulty
from core.storage import Storage
from screens import MainMenuScreen

DEFAULT_SETTINGS = {
    "language": "en",        # en | ru
    "difficulty": "normal",  # easy | normal | hard
    "show_keyboard": True,   # видимость клавиатуры на тренировке
    "theme": "dark",         # dark | light | contrast
}


class PyKeybrApp(App):
    """Корневое приложение: стили, темы, настройки и прогресс (с хранением в sqlite3)."""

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

    def __init__(self) -> None:
        super().__init__()
        # Хранилище и настройки: загружаются из sqlite3 при старте (неделя 7)
        self.storage = Storage()
        self.settings = self.storage.load_settings(DEFAULT_SETTINGS)
        # Прогресс обучения по языкам; лениво загружается из БД в engine_for()
        self._engines: dict[str, AdaptiveEngine] = {}
        atexit.register(self._persist_on_exit)

    def on_mount(self) -> None:
        self.push_screen(MainMenuScreen())

    def difficulty(self) -> Difficulty:
        """Текущий пресет сложности из настроек."""
        return get_difficulty(self.settings.get("difficulty"))

    def engine_for(self, language: str) -> AdaptiveEngine:
        """AdaptiveEngine для языка: создаётся лениво, восстанавливается из БД.

        Сложность синхронизируется при каждом обращении — смена настройки
        сразу влияет на пороги, при этом прогресс сохраняется.
        """
        if language not in self._engines:
            engine = AdaptiveEngine(language, difficulty=self.difficulty())
            engine.load_rows(self.storage.load_key_rows(language))
            self._engines[language] = engine
        else:
            self._engines[language].set_difficulty(self.difficulty())
        return self._engines[language]

    def save_engine(self, language: str) -> None:
        """Сохранить прогресс языка в БД (вызывается после сессии/при выходе с экрана)."""
        engine = self._engines.get(language)
        if engine is not None:
            self.storage.save_key_rows(language, engine.export_rows())

    def save_all(self) -> None:
        for language in self._engines:
            self.save_engine(language)

    def _persist_on_exit(self) -> None:
        try:
            self.save_all()
        except Exception:
            pass

    def apply_theme(self) -> None:
        """Переприменить тему ко всем экранам в стеке."""
        theme_class = f"theme-{self.settings['theme']}"
        for screen in self.screen_stack:
            screen.remove_class("theme-dark", "theme-light", "theme-contrast")
            screen.add_class(theme_class)


if __name__ == "__main__":
    PyKeybrApp().run()
