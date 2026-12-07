"""Экран статистики: реальный прогресс, графики с подписанной шкалой, тепловая карта."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, Vertical
from textual.widgets import Footer, Label

from core.adaptive import AdaptiveTrainer
from core.metrics import format_duration
from screens.base import BaseScreen
from widgets import KeyboardHeatmap, LevelTree, ProgressBar, Sparkline

SERIES_POINTS = 14
ACC_SCALE_LOW = 50.0     # фиксированная шкала точности — графики сравнимы между днями
ACC_SCALE_HIGH = 100.0
WPM_MIN_SPAN = 20.0      # не растягивать шум: колебание 40→42 выглядит спокойным


class StatisticsScreen(BaseScreen):
    CSS = """
    #stats-container {
        width: 100%; height: 100%;
        align: center middle;
        overflow-y: auto;
        scrollbar-background: #2a2a2a;
        scrollbar-background-hover: #333333;
        scrollbar-color: #4b5563;
        scrollbar-color-hover: #6b7280;
        scrollbar-color-active: #4ade80;
        scrollbar-size-vertical: 1;
    }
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
    #level-tree { width: 100%; height: auto; }
    .legend { margin-top: 1; width: 100%; height: auto; align-horizontal: center; }
    .legend-item { margin: 0 1; }
    .mb-2 { margin-bottom: 2; }
    .mt-1 { margin-top: 1; }
    .mt-2 { margin-top: 2; }
    .center-text { width: 100%; text-align: center; }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("d", "toggle_series", "Days/Sessions"),
        Binding("q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        app = self.app
        language = app.settings["language"]
        trainer = AdaptiveTrainer(
            language, unlock_threshold=app.settings["unlock_threshold"] / 100.0
        )
        trainer.load_rows(app.storage.load_key_progress(language))
        self.trainer = trainer
        self.storage = app.storage

        percentage = trainer.progress_percent()
        focus = trainer.focus_key() or "—"
        unlocked_markup = " ".join(f"[#4ade80]{k}[/]" for k in trainer.unlocked) or "—"
        next_keys = trainer.next_keys(5)
        next_markup = " ".join(f"[#6b7280]{k}[/]" for k in next_keys) or "all unlocked"

        with Center(id="stats-container"):
            with Vertical(id="stats-wrapper"):
                yield Label("📊 Statistics Dashboard", classes="title")
                with Vertical(id="stats-layout"):
                    # Левая колонка
                    with Vertical(id="left-col"):
                        yield Label("Learning Progress", classes="section-title")
                        with Vertical(classes="data-row"):
                            yield Label(
                                f"{trainer.level()}/{trainer.total_keys()} letters"
                                f" ({percentage:.0f}%)",
                                classes="text-muted",
                            )
                            yield ProgressBar(percentage, width=None, id="learning-progress")
                        with Vertical(classes="data-row"):
                            yield Label(
                                f"Focus: [bold #fbbf24]{focus}[/]", classes="text-muted"
                            )
                            yield Label(f"Unlocked: {unlocked_markup}", classes="text-muted")
                            yield Label(f"Next: {next_markup}", classes="text-muted")
                        yield Label("History", id="history-title",
                                    classes="section-title mt-2")
                        yield Label("", id="history-summary", classes="text-muted")
                        yield Label("", id="wpm-caption", classes="text-muted")
                        yield Sparkline([], id="wpm-spark", max_width=SERIES_POINTS,
                                        color="#4ade80", min_span=WPM_MIN_SPAN)
                        yield Label("", id="acc-caption", classes="text-muted mt-2")
                        yield Sparkline([], id="acc-spark", max_width=SERIES_POINTS,
                                        color="#fbbf24", low=ACC_SCALE_LOW,
                                        high=ACC_SCALE_HIGH)
                    # Правая колонка
                    with Vertical(id="right-col"):
                        yield Label(
                            "Keyboard Heatmap", classes="center-text section-title mb-2"
                        )
                        with Center(id="heatmap-row"):
                            yield KeyboardHeatmap(
                                trainer.heatmap_status(), layout_name=language
                            )
                        with Horizontal(classes="legend"):
                            yield Label("🟢 good", classes="legend-item")
                            yield Label("🟡 ok", classes="legend-item")
                            yield Label("🔴 weak", classes="legend-item")
                        yield Label(
                            "Level tree", classes="center-text section-title mt-1"
                        )
                        yield LevelTree(
                            trainer.frequency_order,
                            trainer.unlocked,
                            trainer.weights(),
                            focus_key=trainer.focus_key(),
                            threshold=trainer.unlock_threshold,
                            id="level-tree",
                        )
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        # при малом числе дней график по дням бессмысленен — показываем сессии
        self.series_mode = (
            "day" if len(self.storage.daily_stats(SERIES_POINTS)) >= 3 else "session"
        )
        self._update_history()

    # --- Графики ---

    def action_toggle_series(self) -> None:
        self.series_mode = "session" if self.series_mode == "day" else "day"
        self._update_history()

    def _update_history(self) -> None:
        if self.series_mode == "day":
            rows = self.storage.daily_stats(days=SERIES_POINTS)
            label = f"by day · {len(rows)}d"
        else:
            rows = self.storage.session_series(limit=SERIES_POINTS)
            label = f"by session · {len(rows)}"
        self.query_one("#history-title", Label).update(f"History · {label}")

        totals = self.storage.totals()
        if totals["sessions"]:
            summary = (
                f"{totals['sessions']} sess · best {totals['best_wpm']:.0f}"
                f" · avg {totals['avg_wpm']:.0f} wpm · {format_duration(totals['total_time'])}"
            )
        else:
            summary = "No sessions yet — finish a training to fill this"
        self.query_one("#history-summary", Label).update(summary)

        wpm_values = [float(row["wpm"]) for row in rows]
        acc_values = [float(row["accuracy"]) for row in rows]

        wpm_spark = self.query_one("#wpm-spark", Sparkline)
        wpm_spark.set_values(wpm_values)
        acc_spark = self.query_one("#acc-spark", Sparkline)
        acc_spark.set_values(acc_values)

        if wpm_values:
            low, high = wpm_spark.scale()
            wpm_caption = f"WPM · now {wpm_values[-1]:.0f} · scale {low:.0f}–{high:.0f}"
        else:
            wpm_caption = "WPM · no data"
        self.query_one("#wpm-caption", Label).update(wpm_caption)

        if acc_values:
            acc_caption = (
                f"Accuracy · now {acc_values[-1]:.0f}%"
                f" · scale {ACC_SCALE_LOW:.0f}–{ACC_SCALE_HIGH:.0f}%"
            )
        else:
            acc_caption = "Accuracy · no data"
        self.query_one("#acc-caption", Label).update(acc_caption)
