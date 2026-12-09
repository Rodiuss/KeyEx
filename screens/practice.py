"""Экран тренировки: псевдослова, метрики в реальном времени, клавиатура."""

import time

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Container, Horizontal, Vertical
from textual.events import Key
from textual.widgets import Footer, Label, Static

from core.adaptive import AdaptiveEngine
from core.difficulty import Difficulty
from core.generator import ALPHABETS, PseudowordGenerator
from core.metrics import SessionMetrics, format_duration
from screens.base import BaseScreen
from widgets import KeyboardHeatmap

# (режим, длительность в секундах); F2 переключает по кругу
MODES = [("quick", 60), ("quick", 120), ("quick", 180), ("target", 0)]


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
        self.language = self.app.settings["language"]
        self.difficulty: Difficulty = self.app.difficulty()
        # Прогресс (веса + открытые клавиши) живёт на уровне приложения
        self.engine: AdaptiveEngine = self.app.engine_for(self.language)
        self.unlocked = self.engine.unlocked  # общий список: разблокировка видна сразу
        self.generator = PseudowordGenerator(
            self.language, weak_bias=self.difficulty.weak_bias
        )
        self.mode_index = 0

        keyboard = self.query_one("#practice-keyboard", KeyboardHeatmap)
        keyboard.set_layout(self.language)
        keyboard.display = self.app.settings["show_keyboard"]
        keyboard.set_status(self._keyboard_status())

        self._reset_session()
        self.set_interval(0.5, self._tick)

    def on_unmount(self) -> None:
        # уходим с экрана (esc / выход) — сохраняем накопленный прогресс
        if hasattr(self, "language"):
            self.app.save_engine(self.language)

    # ---------- Сессия ----------

    def _generate_text(self, words: int = 60) -> str:
        # длина слов и «перекос» в слабые клавиши задаются сложностью
        return self.generator.generate_text(
            self.unlocked,
            self.engine.weights,
            words=words,
            min_len=self.difficulty.min_len,
            max_len=self.difficulty.max_len,
        )

    def _reset_session(self) -> None:
        self.metrics = SessionMetrics()
        self.text = self._generate_text()
        self.pos = 0
        self.results: list[bool] = []   # правильность символов для отрисовки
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
                was_correct = self.results[-1]
                self.pos -= 1
                self.results.pop()
                # откатываем чистый прогресс, только если стираем верный символ
                self.metrics.record_backspace(time.monotonic(), was_correct=was_correct)
                self._refresh_ui()
            return

        if not event.is_printable or event.character is None:
            return
        event.stop()

        expected = self.text[self.pos]
        is_correct = self.metrics.record(event.character, expected, time.monotonic())
        self.engine.record(expected, is_correct)
        self.results.append(is_correct)
        self.pos += 1

        # Адаптация: весь набор освоен → открываем следующую клавишу
        new_key = self.engine.try_unlock()
        if new_key is not None:
            self._on_unlock(new_key)

        # Догенерируем текст, чтобы он не заканчивался
        if len(self.text) - self.pos < 40:
            self.text += " " + self._generate_text(20)

        self._refresh_ui()
        self._check_target_goal()

    def _on_unlock(self, new_key: str) -> None:
        """Новая клавиша открыта: заменяем ненабранный хвост текста, чтобы она попалась сразу."""
        prefix = self.text[:self.pos]
        sep = " " if prefix and not prefix.endswith(" ") else ""
        self.text = prefix + sep + self._generate_text(20)
        self._update_mode_label()
        self.app.notify(f"New key unlocked: {new_key}", title="Level up")

    # ---------- Отрисовка ----------

    def _keyboard_status(self) -> dict[str, str]:
        return {ch: self.engine.status(ch) for ch in self.engine.keys}

    def _refresh_ui(self) -> None:
        self._render_text()
        self._update_metrics()
        keyboard = self.query_one("#practice-keyboard", KeyboardHeatmap)
        keyboard.set_status(self._keyboard_status())
        expected = self.text[self.pos] if self.pos < len(self.text) else None
        keyboard.set_active_key(expected)

    def _render_text(self) -> None:
        """Окно текста: набранное — серое, ошибки — красные, текущий символ — жёлтый."""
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
        mode, duration = MODES[self.mode_index]
        if mode == "quick":
            text = f"Quick training · {duration // 60} min"
        else:
            text = (
                f"Target training · {self.difficulty.target_accuracy:.0f}% accuracy "
                f"over {self.difficulty.target_min_chars} chars"
            )
        text += f" · {self.difficulty.title}"
        text += f" · keys {len(self.unlocked)}/{len(ALPHABETS[self.language])}"
        focus = self.engine.weakest_key()
        if focus is not None:
            text += f" · focus: {focus}"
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

        mode, duration = MODES[self.mode_index]
        seconds = max(0.0, duration - snap.duration) if mode == "quick" else snap.duration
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
        mode, duration = MODES[self.mode_index]
        if mode == "quick" and self.metrics.started_at is not None:
            if self.metrics.elapsed(time.monotonic()) >= duration:
                self._finish("Time is up")

    def _check_target_goal(self) -> None:
        mode, _ = MODES[self.mode_index]
        if mode != "target":
            return
        total = self.metrics.correct + self.metrics.errors
        if (
            total >= self.difficulty.target_min_chars
            and self.metrics.snapshot(time.monotonic()).accuracy
            >= self.difficulty.target_accuracy
        ):
            self._finish("Target reached")

    def _finish(self, reason: str) -> None:
        self.finished = True
        snap = self.metrics.snapshot(time.monotonic())
        self._update_mode_label()
        self.query_one("#practice-hint", Label).update(
            "ctrl+r — new session · esc — back to menu"
        )
        # История сессий + прогресс клавиш в sqlite3 (неделя 7)
        if snap.duration > 0 and (snap.correct + snap.errors) > 0:
            mode, _ = MODES[self.mode_index]
            self.app.storage.add_session(
                language=self.language,
                mode=mode,
                duration=snap.duration,
                correct=snap.correct,
                net_correct=snap.net_correct,
                errors=snap.errors,
                backspaces=snap.backspaces,
                wpm=snap.wpm,
                cpm=snap.cpm,
                accuracy=snap.accuracy,
            )
        self.app.save_engine(self.language)
        self.app.notify(
            f"WPM {snap.wpm:.0f} · accuracy {snap.accuracy:.1f}% · errors {snap.errors}",
            title=reason,
        )

    # ---------- Действия ----------

    def action_restart(self) -> None:
        self._reset_session()

    def action_toggle_mode(self) -> None:
        self.mode_index = (self.mode_index + 1) % len(MODES)
        self._reset_session()
