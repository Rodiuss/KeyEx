"""Экран статистики: прогресс обучения, тепловая карта и история сессий из sqlite3."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, Vertical
from textual.widgets import Footer, Label

from core.generator import ALPHABETS, FREQUENCY_ORDER
from screens.base import BaseScreen
from widgets import KeyboardHeatmap, ProgressBar

_SPARK_BLOCKS = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float]) -> str:
    """Мини-график WPM по последним сессиям (ASCII/блоки)."""
    if not values:
        return "—"
    lo, hi = min(values), max(values)
    if hi == lo:
        return _SPARK_BLOCKS[3] * len(values)
    return "".join(
        _SPARK_BLOCKS[int((v - lo) / (hi - lo) * (len(_SPARK_BLOCKS) - 1))]
        for v in values
    )


def _format_when(iso: str) -> str:
    """ISO-строку UTC — в компактные дата/время для строки истории."""
    return iso[:16].replace("T", " ")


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
    #history { width: 100%; height: auto; margin-top: 1; }
    .session-row { width: 100%; height: auto; }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        language = self.app.settings["language"]
        engine = self.app.engine_for(language)
        storage = self.app.storage
        alphabet = ALPHABETS[language]
        total = len(alphabet)
        unlocked_count = len(engine.unlocked)
        percentage = round(unlocked_count / total * 100)

        heatmap = {ch: engine.status(ch) for ch in alphabet}
        unlocked_markup = " ".join(f"[#4ade80]{ch}[/]" for ch in engine.unlocked) or "—"
        next_keys = [ch for ch in FREQUENCY_ORDER[language] if ch not in engine.keys][:5]
        next_markup = " ".join(f"[#6b7280]{ch}[/]" for ch in next_keys) or "all keys unlocked"
        focus = engine.weakest_key() or "—"

        attempts = sum(kp.attempts for kp in engine.keys.values())
        hits = sum(kp.hits for kp in engine.keys.values())
        acc_line = f"{hits / attempts * 100:.1f}% accuracy" if attempts else "no keystrokes yet"
        n_sessions = storage.session_count(language)
        best = storage.best_wpm(language)
        summary = f"{attempts} keystrokes · {acc_line} · {n_sessions} sessions · best WPM {best:.0f}"

        recent = storage.recent_sessions(language, limit=20)
        spark = _sparkline([s["wpm"] for s in reversed(recent)])

        with Center(id="stats-container"):
            with Vertical(id="stats-wrapper"):
                yield Label("📊 Statistics Dashboard", classes="title")
                with Vertical(id="stats-layout"):
                    # Левая колонка
                    with Vertical(id="left-col"):
                        yield Label(summary, classes="text-muted mb-2")
                        yield Label("Learning Progress", classes="section-title")
                        with Vertical(classes="data-row"):
                            yield Label(
                                f"{unlocked_count}/{total} letters ({percentage}%)",
                                classes="text-muted",
                            )
                            yield ProgressBar(percentage, width=None, id="learning-progress")
                        with Vertical(classes="data-row mt-2"):
                            yield Label(
                                f"Focus: [bold #fbbf24]{focus}[/]",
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
                            yield KeyboardHeatmap(heatmap, layout_name=language)
                        with Horizontal(classes="legend"):
                            yield Label("🟢 good", classes="legend-item")
                            yield Label("🟡 ok", classes="legend-item")
                            yield Label("🔴 weak", classes="legend-item")
                        yield Label(
                            "Confidence per key (lifetime)",
                            classes="text-muted center-text mt-2",
                        )
                # История сессий (из sqlite3)
                with Vertical(id="history"):
                    yield Label("Recent sessions", classes="section-title")
                    yield Label(f"WPM trend: [#4ade80]{spark}[/]", classes="text-muted")
                    if recent:
                        for s in recent[:5]:
                            yield Label(
                                f"{_format_when(s['finished_at'])} · {s['mode']} · "
                                f"WPM {s['wpm']:.0f} · {s['accuracy']:.1f}%",
                                classes="text-muted session-row",
                            )
                    else:
                        yield Label(
                            "No sessions yet — finish a practice to build history",
                            classes="text-muted",
                        )
        yield Footer()
