"""ASCII-спарклайн для графиков WPM и точности (ТЗ, экран статистики)."""

from rich.text import Text
from textual.widgets import Static


class Sparkline(Static):
    """Мини-график блоками ▁▂▃▄▅▆▇█.

    low/high   — фиксированная шкала (для точности: 50–100%).
    min_span   — минимальный размах автошкалы, чтобы не усиливать шум.
    """

    BLOCKS = "▁▂▃▄▅▆▇█"

    DEFAULT_CSS = """
    Sparkline {
        width: auto;
        height: 1;
    }
    """

    def __init__(self, values=(), *, max_width: int | None = None,
                 color: str = "#4ade80", low: float | None = None,
                 high: float | None = None, min_span: float = 0.0, **kwargs) -> None:
        super().__init__(**kwargs)
        self.values = [float(v) for v in values]
        self.max_width = max_width
        self.color = color
        self.low = low
        self.high = high
        self.min_span = max(0.0, min_span)

    def set_values(self, values) -> None:
        self.values = [float(v) for v in values]
        self.refresh()

    def _window(self) -> list[float]:
        if self.max_width is not None:
            return self.values[-self.max_width:]
        return self.values

    def scale(self) -> tuple[float, float]:
        """Границы шкалы, по которым построен график — их показываем в подписи."""
        values = self._window()
        if not values:
            return 0.0, 1.0
        low = float(self.low) if self.low is not None else min(values)
        high = float(self.high) if self.high is not None else max(values)
        if self.min_span > 0 and (high - low) < self.min_span:
            deficit = self.min_span - (high - low)
            if self.low is None:
                low -= deficit / 2
            if self.high is None:
                high += deficit / 2
        if self.low is None and min(values) >= 0:
            low = max(0.0, low)
        if high <= low:
            high = low + 1.0
        return low, high

    def render(self) -> Text:
        values = self._window()
        if not values:
            return Text("no data", style="#6b7280", no_wrap=True)
        low, high = self.scale()
        span = high - low
        text = Text(no_wrap=True, overflow="crop")
        for value in values:
            ratio = max(0.0, min(1.0, (value - low) / span))
            text.append(self.BLOCKS[int(ratio * (len(self.BLOCKS) - 1))], style=self.color)
        return text
