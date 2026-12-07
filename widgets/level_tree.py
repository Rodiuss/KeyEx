"""Дерево уровней: путь разблокировки клавиш по частотности (ТЗ, экран статистики).

Строки центрируются вручную по фактической ширине виджета, поэтому блок стоит
по центру панели при любой ширине терминала и любом размере алфавита.
"""

from rich.text import Text
from textual.widgets import Static

CAP_WIDTH = 3          # ячейка « K »
GAP = 1                # пробел между ячейками
MIN_COLUMNS = 4
FALLBACK_WIDTH = 35

LOCKED_STYLE = "#9ca3af on #3f3f46"
NEXT_STYLE = "bold #fbbf24 on #3f3410"
GOOD_STYLE = "bold #052e16 on #4ade80"
OK_STYLE = "bold #3b2f05 on #fbbf24"
WEAK_STYLE = "bold #450a0a on #f87171"


class LevelTree(Static):
    """Плитки клавиш в порядке частотности: изученные lit, закрытые приглушены."""

    DEFAULT_CSS = """
    LevelTree {
        width: 100%;
        height: auto;
    }
    """

    def __init__(
        self,
        key_order=(),
        unlocked_keys=(),
        key_weights=None,
        *,
        focus_key: str | None = None,
        threshold: float = 0.8,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        # имена не пересекаются с атрибутами Widget (layout, focus, size…)
        self.key_order = list(key_order)
        self.unlocked_keys = set(unlocked_keys)
        self.key_weights = dict(key_weights or {})
        self.focus_key = focus_key
        self.threshold = threshold

    def set_state(
        self,
        key_order,
        unlocked_keys,
        key_weights=None,
        *,
        focus_key: str | None = None,
        threshold: float = 0.8,
    ) -> None:
        self.key_order = list(key_order)
        self.unlocked_keys = set(unlocked_keys)
        self.key_weights = dict(key_weights or {})
        self.focus_key = focus_key
        self.threshold = threshold
        self.refresh()

    def on_resize(self) -> None:
        self.refresh()

    def _next_key(self) -> str | None:
        for key in self.key_order:
            if key not in self.unlocked_keys:
                return key
        return None

    def _cap_style(self, key: str, next_key: str | None) -> str:
        if key not in self.unlocked_keys:
            return NEXT_STYLE if key == next_key else LOCKED_STYLE
        weight = self.key_weights.get(key, 0.0)
        if weight >= self.threshold:
            style = GOOD_STYLE
        elif weight >= self.threshold * 0.4:
            style = OK_STYLE
        else:
            style = WEAK_STYLE
        if key == self.focus_key:
            style += " underline"
        return style

    def render(self) -> Text:
        if not self.key_order:
            return Text("no keys", style="dim", no_wrap=True)

        width = self.size.width or FALLBACK_WIDTH
        columns = max(MIN_COLUMNS, width // (CAP_WIDTH + GAP))
        next_key = self._next_key()

        text = Text(no_wrap=True, overflow="crop")
        for index in range(0, len(self.key_order), columns):
            row = self.key_order[index:index + columns]
            if index:
                text.append("\n")
            visible = len(row) * CAP_WIDTH + (len(row) - 1) * GAP
            text.append(" " * max(0, (width - visible) // 2))
            for position, key in enumerate(row):
                if position:
                    text.append(" " * GAP)
                text.append(f" {key.upper()} ", style=self._cap_style(key, next_key))

        learned = sum(1 for key in self.key_order if key in self.unlocked_keys)
        caption = f"{learned}/{len(self.key_order)} learned"
        caption += f" · next {next_key.upper()}" if next_key else " · all unlocked"
        text.append("\n")
        text.append(" " * max(0, (width - len(caption)) // 2))
        text.append(caption, style="dim")
        return text
