"""Экран статистики: прогресс обучения и тепловая карта клавиатуры."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, Vertical
from textual.widgets import Footer, Label

from screens.base import BaseScreen
from widgets import KeyboardHeatmap, ProgressBar

# Демо-данные; позже — загрузка из sqlite3 (ТЗ, неделя 7)
ALL_KEYS = "qwertyuiopasdfghjklzxcvbnm"
UNLOCKED = ["f", "j", "d", "k"]
NEXT_KEYS = ["s", "l", "g", "h", "r"]
FOCUS_KEY = "k"


class StatisticsScreen(BaseScreen):
    CSS = """
    #stats-container { width: 100%; height: 100%; align: center middle; }
    #stats-wrapper { width: 100%; max-width: 100; height: auto; }
    #stats-layout {
        width: 100%; height: auto;
        layout: grid;
        grid-size: 2;
        grid-columns: 1fr 1fr;
        grid-rows: auto;
        grid-gutter: 1 2;
    }
    .data-row { height: auto; margin-bottom: 1; }
    #left-col { width: 100%; height: auto; }
    #learning-progress { width: 100%; height: 1; }
    #right-col { width: 100%; height: auto; padding: 1 1; }
    #heatmap-row { width: 100%; height: auto; }
    .legend { margin-top: 1; width: 100%; height: auto; align-horizontal: center; }
    .legend-item { margin: 0 1; }
    .mb-2 { margin-bottom: 2; }
    .mt-2 { margin-top: 2; }
    .center-text { width: 100%; text-align: center; }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        percentage = round(len(UNLOCKED) / 26 * 100)
        heatmap = {k: ("good" if k in UNLOCKED else "default") for k in ALL_KEYS}
        unlocked_markup = " ".join(f"[#4ade80]{k}[/]" for k in UNLOCKED)
        next_markup = " ".join(f"[#6b7280]{k}[/]" for k in NEXT_KEYS)

        with Center(id="stats-container"):
            with Vertical(id="stats-wrapper"):
                # Заголовок над обеими колонками, по центру всей раскладки
                yield Label("📊 Statistics Dashboard", classes="title")
                with Vertical(id="stats-layout"):
                    # Левая колонка
                    with Vertical(id="left-col"):
                        yield Label("No history yet", classes="text-muted mb-2")
                        yield Label("Learning Progress", classes="section-title")
                        with Vertical(classes="data-row"):
                            yield Label(
                                f"{len(UNLOCKED)}/26 letters ({percentage}%)",
                                classes="text-muted",
                            )
                            yield ProgressBar(percentage, width=None, id="learning-progress")
                        with Vertical(classes="data-row mt-2"):
                            yield Label(
                                f"Focus: [bold #fbbf24]{FOCUS_KEY}[/]",
                                classes="text-muted",
                            )
                            yield Label(f"Unlocked: {unlocked_markup}", classes="text-muted")
                            yield Label(f"Next: {next_markup}", classes="text-muted")
                    # Правая колонка
                    with Vertical(id="right-col"):
                        yield Label(
                            "Keyboard Heatmap",
                            classes="center-text section-title mb-2",
                        )
                        with Center(id="heatmap-row"):
                            yield KeyboardHeatmap(heatmap)
                        with Horizontal(classes="legend"):
                            yield Label("🟢 good", classes="legend-item")
                            yield Label("🟡 ok", classes="legend-item")
                            yield Label("🔴 weak", classes="legend-item")
                        yield Label("No data yet", classes="text-muted center-text mt-2")
        yield Footer()
