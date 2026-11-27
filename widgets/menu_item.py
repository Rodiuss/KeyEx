"""Пункт меню со стрелкой-курсором."""

from textual.app import ComposeResult
from textual.widgets import Label, ListItem


class MenuItem(ListItem):
    def __init__(self, label: str, action_key: str = "", **kwargs) -> None:
        super().__init__(**kwargs)
        self.action_key = action_key or label
        self._label_text = label
        self._selected = False
        self._label = Label(self._format())

    def _format(self) -> str:
        return f"{'▶' if self._selected else ' '} {self._label_text}"

    def compose(self) -> ComposeResult:
        yield self._label

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._label.update(self._format())

    def set_text(self, text: str) -> None:
        """Обновить подпись, сохранив состояние курсора (для настроек)."""
        self._label_text = text
        self._label.update(self._format())
