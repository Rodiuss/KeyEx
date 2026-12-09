"""Уровни сложности: параметры генерации, адаптации и целей тренировки.

Пресет «normal» повторяет исходные значения алгоритма, поэтому существующий
прогресс и тесты остаются валидными. Модуль не зависит от UI.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_DIFFICULTY = "normal"


@dataclass(frozen=True)
class Difficulty:
    """Набор параметров одного уровня сложности."""

    name: str
    title: str

    # генерация псевдослов
    min_len: int
    max_len: int
    weak_bias: float

    # адаптация и разблокировка
    unlock_threshold: float
    ok_threshold: float
    min_attempts: int
    weight_gain: float
    weight_penalty: float

    # «Целевая тренировка»
    target_accuracy: float
    target_min_chars: int


DIFFICULTIES: dict[str, Difficulty] = {
    "easy": Difficulty(
        name="easy", title="Easy",
        min_len=3, max_len=5, weak_bias=1.5,
        unlock_threshold=0.80, ok_threshold=0.50, min_attempts=12,
        weight_gain=0.03, weight_penalty=0.10,
        target_accuracy=85.0, target_min_chars=80,
    ),
    "normal": Difficulty(
        name="normal", title="Normal",
        min_len=3, max_len=8, weak_bias=2.0,
        unlock_threshold=0.90, ok_threshold=0.60, min_attempts=20,
        weight_gain=0.02, weight_penalty=0.15,
        target_accuracy=90.0, target_min_chars=120,
    ),
    "hard": Difficulty(
        name="hard", title="Hard",
        min_len=5, max_len=10, weak_bias=2.5,
        unlock_threshold=0.95, ok_threshold=0.65, min_attempts=30,
        weight_gain=0.015, weight_penalty=0.22,
        target_accuracy=95.0, target_min_chars=160,
    ),
}

# порядок переключения в настройках
DIFFICULTY_ORDER = ["easy", "normal", "hard"]


def get_difficulty(name: str | None) -> Difficulty:
    """Пресет по имени; неизвестное/пустое значение — normal (защита от битой БД)."""
    if not name:
        return DIFFICULTIES[DEFAULT_DIFFICULTY]
    return DIFFICULTIES.get(str(name).lower(), DIFFICULTIES[DEFAULT_DIFFICULTY])
