"""Виртуальная клавиатура с тепловой картой (QWERTY / ЙЦУКЕН)."""

from rich.text import Text
from textual.widgets import Static


class KeyboardHeatmap(Static):
    """Раскладка с цветовой маркировкой уверенности по клавишам.

    status: dict key -> 'good' | 'ok' | 'weak' | 'default'
    active_key: клавиша, которую нужно нажать сейчас (подсветка на тренировке)
    layout_name: 'en' (QWERTY) | 'ru' (ЙЦУКЕН)
    """

    DEFAULT_CSS = """
    KeyboardHeatmap {
        width: auto;
        height: auto;
    }
    """

    LAYOUTS = {
        "en": [
            ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
            ["A", "S", "D", "F", "G", "H", "J", "K", "L"],
            ["Z", "X", "C", "V", "B", "N", "M"],
        ],
        "ru": [
            ["Й", "Ц", "У", "К", "Е", "Н", "Г", "Ш", "Щ", "З", "Х", "Ъ"],
            ["Ф", "Ы", "В", "А", "П", "Р", "О", "Л", "Д", "Ж", "Э"],
            ["Я", "Ч", "С", "М", "И", "Т", "Ь", "Б", "Ю"],
        ],
    }

    COLORS = {
        "good": "#4ade80",     # green
        "ok": "#fbbf24",       # yellow
        "weak": "#f87171",     # red
        "default": "#6b7280",  # gray
    }

    def __init__(self, status: dict | None = None, layout_name: str = "en",
                 active_key: str | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.status = status or {}
        # ВАЖНО: не `layout` — это имя занято свойством Widget.layout (read-only)
        self.layout_name = layout_name
        self.active_key = active_key.lower() if active_key else None

    def set_status(self, status: dict) -> None:
        self.status = status
        self.refresh()

    def set_active_key(self, key: str | None) -> None:
        self.active_key = key.lower() if key else None
        self.refresh()

    def set_layout(self, layout_name: str) -> None:
        """Сменить раскладку (en / ru) и перерисовать."""
        self.layout_name = layout_name
        self.refresh()

    def render(self) -> Text:
        rows = self.LAYOUTS.get(self.layout_name, self.LAYOUTS["en"])
        # no_wrap гарантирует, что ряды клавиатуры никогда не переносятся
        text = Text(no_wrap=True, overflow="crop")
        for row_index, row in enumerate(rows):
            if row_index:
                text.append("\n")
            # «Лесенка» рядов, как на реальной клавиатуре
            text.append(" " * row_index)
            for key_index, key in enumerate(row):
                if key_index:
                    text.append("  ")
                k = key.lower()
                if k == self.active_key:
                    text.append(key, style="bold black on #38bdf8")
                else:
                    color = self.COLORS.get(
                        self.status.get(k, "default"), self.COLORS["default"]
                    )
                    text.append(key, style=color)
        return text
