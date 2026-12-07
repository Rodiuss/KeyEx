"""Метрики тренировки: WPM/CPM/точность и keystroke dynamics (ТЗ, недели 3–4).

Модуль не зависит от UI и от системного времени: все отметки времени
передаются снаружи, что делает расчёты полностью детерминированными в тестах.

Честные WPM/CPM: скорость считается по «чистому прогрессу» (net_correct) —
числу позиций текста, набранных верно. Повторный набор той же позиции после
Backspace не раздувает скорость. Точность при этом считается по ВСЕМ нажатиям,
поэтому ошибки и исправления не «стираются».
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

CHARS_PER_WORD = 5  # стандартное «слово» в WPM


def wpm(correct_chars: int, elapsed_seconds: float) -> float:
    """Слов в минуту: (правильные символы / 5) / минуты."""
    if elapsed_seconds <= 0 or correct_chars <= 0:
        return 0.0
    return (correct_chars / CHARS_PER_WORD) / (elapsed_seconds / 60.0)


def cpm(correct_chars: int, elapsed_seconds: float) -> float:
    """Знаков в минуту."""
    if elapsed_seconds <= 0 or correct_chars <= 0:
        return 0.0
    return correct_chars / (elapsed_seconds / 60.0)


def accuracy(correct: int, errors: int) -> float:
    """Точность в процентах; при отсутствии ввода — 100%."""
    total = correct + errors
    return 100.0 if total <= 0 else correct / total * 100.0


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    return f"{total // 60}:{total % 60:02d}"


@dataclass
class KeyStat:
    """Статистика по одной клавише (по ожидаемому символу)."""

    hits: int = 0
    misses: int = 0
    intervals: list[float] = field(default_factory=list)

    @property
    def attempts(self) -> int:
        return self.hits + self.misses

    @property
    def accuracy(self) -> float:
        return accuracy(self.hits, self.misses)

    @property
    def mean_interval(self) -> float:
        return mean(self.intervals)


@dataclass(frozen=True)
class Snapshot:
    """Снимок метрик сессии для UI и сохранения в БД.

    correct — все верные нажатия (включая повторные после Backspace);
    net_correct — чистый прогресс: верно набранные позиции текста.
    """

    duration: float
    correct: int
    net_correct: int
    errors: int
    backspaces: int
    wpm: float
    cpm: float
    accuracy: float
    mean_interval: float
    keys: dict[str, KeyStat]


class SessionMetrics:
    """Накопитель событий одной тренировочной сессии."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.started_at: float | None = None
        self.last_event_at: float | None = None
        self.correct = 0
        self.net_correct = 0
        self.errors = 0
        self.backspaces = 0
        self.intervals: list[float] = []
        self.keys: dict[str, KeyStat] = {}

    # --- События ---

    def record(self, char: str, expected: str, timestamp: float) -> bool:
        """Зафиксировать нажатие печатного символа. Возвращает признак верности."""
        if self.started_at is None:
            self.started_at = timestamp
        interval = (
            None if self.last_event_at is None
            else max(0.0, timestamp - self.last_event_at)
        )
        self.last_event_at = timestamp

        is_correct = char == expected
        stat = self.keys.setdefault(expected, KeyStat())
        if is_correct:
            self.correct += 1
            self.net_correct += 1
            stat.hits += 1
        else:
            self.errors += 1
            stat.misses += 1
        if interval is not None:
            stat.intervals.append(interval)
            self.intervals.append(interval)
        return is_correct

    def record_backspace(self, timestamp: float, *, was_correct: bool) -> None:
        """Исправления не «стирают» ошибку — точность считается по всем нажатиям.

        was_correct: был ли стираемый символ набран верно. Только в этом случае
        откатывается чистый прогресс (net_correct), чтобы повторный набор той же
        позиции не раздувал WPM/CPM.
        """
        if self.started_at is None:
            self.started_at = timestamp
        self.last_event_at = timestamp
        self.backspaces += 1
        if was_correct:
            self.net_correct = max(0, self.net_correct - 1)

    # --- Расчёты ---

    def elapsed(self, now: float) -> float:
        return 0.0 if self.started_at is None else max(0.0, now - self.started_at)

    def snapshot(self, now: float) -> Snapshot:
        duration = self.elapsed(now)
        return Snapshot(
            duration=duration,
            correct=self.correct,
            net_correct=self.net_correct,
            errors=self.errors,
            backspaces=self.backspaces,
            wpm=wpm(self.net_correct, duration),
            cpm=cpm(self.net_correct, duration),
            accuracy=accuracy(self.correct, self.errors),
            mean_interval=mean(self.intervals),
            # копия, чтобы снимок не мутировал при последующих нажатиях
            keys={
                ch: KeyStat(stat.hits, stat.misses, list(stat.intervals))
                for ch, stat in self.keys.items()
            },
        )

    def slowest_key(self) -> tuple[str, float] | None:
        """Клавиша с наибольшей средней задержкой перед нажатием."""
        measured = [
            (key, stat.mean_interval)
            for key, stat in self.keys.items()
            if stat.intervals
        ]
        return max(measured, key=lambda pair: pair[1]) if measured else None
