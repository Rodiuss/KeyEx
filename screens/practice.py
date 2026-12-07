"""Экран тренировки: адаптивные псевдослова, метрики, клавиатура, сохранение."""

import time

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Container, Horizontal, Vertical
from textual.events import Key
from textual.widgets import Footer, Label, Static

from core.adaptive import AdaptiveTrainer
from core.generator import PseudowordGenerator
from core.metrics import SessionMetrics, format_duration
from screens.base import BaseScreen
from widgets import KeyboardHeatmap

MODES = ("quick", "target")   # F2 переключает; параметры берутся из настроек


class PracticeScreen(BaseScreen):
    CSS = """
    #practice-container {
        width: 100%;
        height: 100%;
        align: center middle;
    }
    #practice-wrapper {
        width: 100%;
        max-width: 76;
        height: auto;
    }
    #mode-label {
        width: 100%; height: auto;
        text-align: center;
        margin-bottom: 1;
    }
    #typing-text {
        width: 100%; height: auto; min-height: 3;
        text-align: center;
        margin-bottom: 1;
    }
    #metrics {
        width: 100%; height: auto;
        align: center middle;
    }
    .metric { margin: 0 2; }
    #dynamics {
        width: 100%; height: auto;
        text-align: center;
    }
    #keyboard-row {
        width: 100%; height: auto;
        margin-top: 1;
    }
    #practice-hint {
        width: 100%; height: auto;
        text-align: center;
        margin-top: 1;
    }
    """

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("ctrl+r", "restart", "Restart"),
        Binding("f2", "toggle_mode", "Mode"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="practice-container"):
            with Vertical(id="practice-wrapper"):
                yield Label("", id="mode-label", classes="text-muted")
                yield Static("", id="typing-text")
                with Horizontal(id="metrics"):
                    yield Label("WPM: 0", id="m-wpm", classes="metric")
                    yield Label("CPM: 0", id="m-cpm", classes="metric")
                    yield Label("Accuracy: 100%", id="m-acc", classes="metric")
                    yield Label("Errors: 0", id="m-err", classes="metric")
                    yield Label("0:00", id="m-time", classes="metric")
                yield Label("avg keystroke: —", id="dynamics", classes="text-muted")
                with Center(id="keyboard-row"):
                    yield KeyboardHeatmap(id="practice-keyboard")
                yield Label(
                    "type to start · esc back · ctrl+r restart · f2 mode",
                    id="practice-hint", classes="text-muted",
                )
        yield Footer()

    def on_mount(self) -> None:
        super().on_mount()
        settings = self.app.settings
        self.storage = self.app.storage
        self.language = settings["language"]
        self.target_accuracy = float(settings["target_accuracy"])
        self.min_chars = int(settings["min_chars"])
        self.quick_seconds = int(settings["session_minutes"]) * 60
        self.mode_index = 0

        self.generator = PseudowordGenerator(self.language)
        self.trainer = AdaptiveTrainer(
            self.language, unlock_threshold=settings["unlock_threshold"] / 100.0
        )
        self.trainer.load_rows(self.storage.load_key_progress(self.language))
        self.unlocked = list(self.trainer.unlocked)

        keyboard = self.query_one("#practice-keyboard", KeyboardHeatmap)
        keyboard.set_layout(self.language)
        keyboard.display = settings["show_keyboard"]

        self._reset_session()
        self.set_interval(0.5, self._tick)

    def on_unmount(self) -> None:
        # обучение сохраняем даже если сессия не завершена
        trainer = getattr(self, "trainer", None)
        storage = getattr(self, "storage", None)
        if trainer is not None and storage is not None:
            storage.save_key_progress(self.language, trainer.export_rows())

    # ---------- Сессия ----------

    def _generate_text(self, words: int = 60) -> str:
        return self.generator.generate_text(
            self.unlocked, self.trainer.weights(), words=words
        )

    def _reset_session(self) -> None:
        self.metrics = SessionMetrics()
        self.text = self._generate_text()
        self.pos = 0
        self.results: list[bool] = []
        self.finished = False
        self.query_one("#practice-hint", Label).update(
            "type to start · esc back · ctrl+r restart · f2 mode"
        )
        self._update_mode_label()
        self._refresh_ui()

    # ---------- Ввод ----------

    def on_key(self, event: Key) -> None:
        if self.finished:
            return

        if event.key == "backspace":
            event.stop()
            if self.pos > 0:
                self.pos -= 1
                self.results.pop()
                self.metrics.record_backspace(time.monotonic())
                self._refresh_ui()
            return

        if not event.is_printable or event.character is None:
            return
        event.stop()

        expected = self.text[self.pos]
        is_correct = self.metrics.record(event.character, expected, time.monotonic())
        self.results.append(is_correct)
        self.pos += 1

        interval = self.metrics.intervals[-1] if self.metrics.intervals else None
        self.trainer.observe(expected, is_correct, interval)
        new_key = self.trainer.maybe_unlock()
        if new_key is not None:
            self.unlocked = list(self.trainer.unlocked)
            self.text += " " + self._generate_text(20)
            self.app.notify(
                f"New key unlocked: {new_key.upper()}", title="Level up"
            )

        if len(self.text) - self.pos < 40:
            self.text += " " + self._generate_text(20)

        self._refresh_ui()
        self._check_target_goal()

    # ---------- Отрисовка ----------

    def _refresh_ui(self) -> None:
        self._render_text()
        self._update_metrics()
        keyboard = self.query_one("#practice-keyboard", KeyboardHeatmap)
        keyboard.set_status(self.trainer.heatmap_status())
        expected = self.text[self.pos] if self.pos < len(self.text) else None
        keyboard.set_active_key(expected)

    def _render_text(self) -> None:
        start = max(0, self.pos - 24)
        end = min(len(self.text), self.pos + 64)
        parts: list[str] = []
        if start > 0:
            parts.append("[#6b7280]…[/]")
        for i in range(start, end):
            ch = self.text[i]
            if i < self.pos:
                if self.results[i]:
                    parts.append(f"[#6b7280]{ch}[/]")
                else:
                    shown = ch if ch != " " else "·"
                    parts.append(f"[white on #b91c1c]{shown}[/]")
            elif i == self.pos:
                parts.append(f"[bold black on #fbbf24]{ch}[/]")
            else:
                parts.append(ch)
        if end < len(self.text):
            parts.append("[#6b7280]…[/]")
        self.query_one("#typing-text", Static).update("".join(parts))

    def _update_mode_label(self) -> None:
        mode = MODES[self.mode_index]
        if mode == "quick":
            text = f"Quick · {self.quick_seconds // 60} min"
        else:
            text = f"Target · {self.target_accuracy:.0f}% over {self.min_chars} chars"
        text += f" · level {self.trainer.level()}/{self.trainer.total_keys()}"
        if self.finished:
            text += " · finished"
        self.query_one("#mode-label", Label).update(text)

    def _update_metrics(self) -> None:
        snap = self.metrics.snapshot(time.monotonic())

        self.query_one("#m-wpm", Label).update(f"WPM: {snap.wpm:.0f}")
        self.query_one("#m-cpm", Label).update(f"CPM: {snap.cpm:.0f}")
        self.query_one("#m-acc", Label).update(f"Accuracy: {snap.accuracy:.0f}%")
        self.query_one("#m-err", Label).update(
            f"Errors: {snap.errors} (⌫ {snap.backspaces})"
        )

        seconds = (
            max(0.0, self.quick_seconds - snap.duration)
            if MODES[self.mode_index] == "quick" else snap.duration
        )
        self.query_one("#m-time", Label).update(format_duration(seconds))

        dynamics = (
            f"avg keystroke: {snap.mean_interval * 1000:.0f} ms"
            if snap.mean_interval else "avg keystroke: —"
        )
        slowest = self.metrics.slowest_key()
        if slowest is not None:
            dynamics += f" · slowest: {slowest[0]} ({slowest[1] * 1000:.0f} ms)"
        self.query_one("#dynamics", Label).update(dynamics)

    # ---------- Таймер и завершение ----------

    def _tick(self) -> None:
        if not self.is_mounted or self.finished:
            return
        self._update_metrics()
        if MODES[self.mode_index] == "quick" and self.metrics.started_at is not None:
            if self.metrics.elapsed(time.monotonic()) >= self.quick_seconds:
                self._finish("Time is up")

    def _check_target_goal(self) -> None:
        if MODES[self.mode_index] != "target":
            return
        total = self.metrics.correct + self.metrics.errors
        if total < self.min_chars:
            return
        if self.metrics.snapshot(time.monotonic()).accuracy >= self.target_accuracy:
            self._finish("Target reached")

    def _finish(self, reason: str) -> None:
        self.finished = True
        snap = self.metrics.snapshot(time.monotonic())
        self._persist_session(snap)
        self._update_mode_label()
        self.query_one("#practice-hint", Label).update(
            "ctrl+r — new session · esc — back to menu"
        )
        self.app.notify(
            f"WPM {snap.wpm:.0f} · accuracy {snap.accuracy:.1f}% · errors {snap.errors}",
            title=reason,
        )

    def _persist_session(self, snap) -> None:
        self.storage.save_key_progress(self.language, self.trainer.export_rows())
        # сессии короче 10 нажатий — мусор, они искажают графики
        if snap.correct + snap.errors < 10:
            return
        self.storage.save_session(
            language=self.language,
            mode=MODES[self.mode_index],
            duration=snap.duration,
            wpm=snap.wpm,
            cpm=snap.cpm,
            accuracy=snap.accuracy,
            correct=snap.correct,
            errors=snap.errors,
            backspaces=snap.backspaces,
        )

    # ---------- Действия ----------

    def action_restart(self) -> None:
        self._reset_session()

    def action_toggle_mode(self) -> None:
        self.mode_index = (self.mode_index + 1) % len(MODES)
        self._reset_session()
