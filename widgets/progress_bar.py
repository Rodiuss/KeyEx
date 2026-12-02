"""Кастомный прогресс-бар на символах блоков."""

from textual.reactive import reactive
from textual.widgets import Static


class ProgressBar(Static):
    """Горизонтальный прогресс-бар: █ заполнено, ░ пусто.

    width: фиксированная длина в символах;
           None — растягивать на всю ширину виджета (ширина задаётся через CSS).
    """

    DEFAULT_CSS = """
    ProgressBar {
        width: auto;
        height: 1;
    }
    """

    percentage = reactive(0.0)

    def __init__(self, percentage: float, width: int | None = 30, **kwargs) -> None:
        super().__init__(**kwargs)
        self.bar_width = width
        self.percentage = percentage

    def on_resize(self) -> None:
        # при изменении ширины окна пересчитываем длину бара
        self.refresh()

    def render(self) -> str:
        p = max(0.0, min(100.0, self.percentage))
        if self.bar_width is not None:
            length = self.bar_width
        else:
            # геометрия может быть ещё не рассчитана — берём разумный запас
            length = self.size.width or 30
        length = max(1, length)
        filled = int(length * p / 100)
        empty = length - filled
        return f"[#4ade80]{'█' * filled}[/][#4b5563]{'░' * empty}[/]"
