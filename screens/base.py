"""Базовый экран: применяет выбранную тему.

Важно: в наследниках при переопределении on_mount вызывать super().on_mount().
"""

from textual.screen import Screen


class BaseScreen(Screen):
    def on_mount(self) -> None:
        self.add_class(f"theme-{self.app.settings['theme']}")
