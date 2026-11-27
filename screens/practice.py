"""Экран тренировки: псевдослова, метрики в реальном времени, клавиатура."""

import random
import time

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Center, Container, Horizontal, Vertical
from textual.events import Key
from textual.widgets import Footer, Label, Static

from screens.base import BaseScreen
from widgets import KeyboardHeatmap

# Стартовые наборы клавиш (адаптивная разблокировка — недели 5–6 по ТЗ)
UNLOCKED_KEYS = {
    "en": ["f", "j", "d", "k"],
    "ru": ["а", "о", "и", "м", "н"],
}

# (режим, длительность в секундах); F2 переключает по кругу
MODES = [("quick", 60), ("quick", 120), ("quick", 180), ("target", 0)]

TARGET_ACCURACY = 90.0   # цель по точности для «Целевой тренировки»
TARGET_MIN_CHARS = 120   # минимум символов перед проверкой цели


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
        # Container имеет явную ширину 100% — проценты детей резолвятся корректно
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
        self.unlocked = list(UNLOCKED_KEYS[self.language])
        self.mode_index = 0

        keyboard = self.query_one("#practice-keyboard", KeyboardHeatmap)
        keyboard.set_layout(self.language)
        keyboard.display = self.app.settings["show_keyboard"]
        keyboard.set_status({key: "good" for key in self.unlocked})

        self._reset_session()
        self.set_interval(0.5, self._tick)

    # ---------- Сессия ----------

    def _generate_text(self, words: int = 60) -> str:
        # TODO: заменить на генератор псевдослов на цепях Маркова (ТЗ, недели 3–4)
        return " ".join(
            "".join(random.choices(self.unlocked, k=random.randint(3, 6)))
            for _ in range(words)
        )

    def _reset_session(self) -> None:
        self.text = self._generate_text()
        self.pos = 0
        self.results: list[bool] = []       # правильность каждого набранного символа
        self.correct = 0
        self.errors = 0
        self.backspaces = 0
        self.start_time: float | None = None  # таймер стартует с первого нажатия
        self.finished = False
        self.query_one("#practice-hint", Label).update(
            "type to start · esc back · ctrl+r restart · f2 mode"
        )
        self._update_mode_label()
        self._refresh_ui()

    def _elapsed(self) -> float:
        return 0.0 if self.start_time is None else time.monotonic() - self.start_time

    # ---------- Ввод ----------

    def on_key(self, event: Key) -> None:
        if self.finished:
            return

        if event.key == "backspace":
            event.stop()
            if self.pos > 0:
                self.pos -= 1
                self.results.pop()
                self.backspaces += 1
                self._refresh_ui()
            return

        if not event.is_printable or event.character is None:
            return
        event.stop()

        if self.start_time is None:
            self.start_time = time.monotonic()

        is_correct = event.character == self.text[self.pos]
        self.results.append(is_correct)
        if is_correct:
            self.correct += 1
        else:
            self.errors += 1
        self.pos += 1

        # Догенерируем текст, чтобы он не заканчивался
        if len(self.text) - self.pos < 40:
            self.text += " " + self._generate_text(20)

        self._refresh_ui()
        self._check_target_goal()

    # ---------- Отрисовка ----------

    def _refresh_ui(self) -> None:
        self._render_text()
        self._update_metrics()
        expected = self.text[self.pos] if self.pos < len(self.text) else None
        self.query_one("#practice-keyboard", KeyboardHeatmap).set_active_key(expected)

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
            text = f"Target training · {TARGET_ACCURACY:.0f}% accuracy over {TARGET_MIN_CHARS} chars"
        if self.finished:
            text += " · finished"
        self.query_one("#mode-label", Label).update(text)

    def _update_metrics(self) -> None:
        elapsed = self._elapsed()
        minutes = elapsed / 60.0
        wpm = (self.correct / 5.0) / minutes if minutes > 0 else 0.0
        cpm = self.correct / minutes if minutes > 0 else 0.0
        total = self.correct + self.errors
        accuracy = self.correct / total * 100.0 if total else 100.0

        self.query_one("#m-wpm", Label).update(f"WPM: {wpm:.0f}")
        self.query_one("#m-cpm", Label).update(f"CPM: {cpm:.0f}")
        self.query_one("#m-acc", Label).update(f"Accuracy: {accuracy:.0f}%")
        self.query_one("#m-err", Label).update(f"Errors: {self.errors} (⌫ {self.backspaces})")

        mode, duration = MODES[self.mode_index]
        seconds = max(0.0, duration - elapsed) if mode == "quick" else elapsed
        self.query_one("#m-time", Label).update(f"{int(seconds // 60)}:{int(seconds % 60):02d}")

    # ---------- Таймер и завершение ----------

    def _tick(self) -> None:
        if not self.is_mounted or self.finished:
            return
        self._update_metrics()
        mode, duration = MODES[self.mode_index]
        if mode == "quick" and self.start_time is not None:
            if self._elapsed() >= duration:
                self._finish("Time is up")

    def _check_target_goal(self) -> None:
        mode, _ = MODES[self.mode_index]
        if mode != "target":
            return
        total = self.correct + self.errors
        if total >= TARGET_MIN_CHARS and self.correct / total * 100.0 >= TARGET_ACCURACY:
            # TODO: разблокировать следующую клавишу (адаптивный алгоритм, недели 5–6)
            self._finish("Target reached")

    def _finish(self, reason: str) -> None:
        self.finished = True
        elapsed = max(self._elapsed(), 1e-6)
        wpm = (self.correct / 5.0) / (elapsed / 60.0)
        total = self.correct + self.errors
        accuracy = self.correct / total * 100.0 if total else 100.0
        self._update_mode_label()
        self.query_one("#practice-hint", Label).update(
            "ctrl+r — new session · esc — back to menu"
        )
        self.app.notify(
            f"WPM {wpm:.0f} · accuracy {accuracy:.1f}% · errors {self.errors}",
            title=reason,
        )

    # ---------- Действия ----------

    def action_restart(self) -> None:
        self._reset_session()

    def action_toggle_mode(self) -> None:
        self.mode_index = (self.mode_index + 1) % len(MODES)
        self._reset_session()
