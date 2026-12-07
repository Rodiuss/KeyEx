"""Адаптивный алгоритм: веса уверенности клавиш и разблокировка уровней (ТЗ, недели 5–6).

Модуль не зависит от UI и системного времени. Состояние живёт на уровне
приложения (по одному экземпляру на язык); сериализация в sqlite3 — через
export_rows()/load_rows() и core/storage.py (неделя 7).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from core.generator import ALPHABETS, FREQUENCY_ORDER, INITIAL_KEYS

INITIAL_WEIGHT = 0.5
NEW_KEY_WEIGHT = 0.3
WEIGHT_GAIN = 0.02
WEIGHT_PENALTY = 0.15
UNLOCK_THRESHOLD = 0.9
OK_THRESHOLD = 0.6
MIN_ATTEMPTS = 20
WEIGHT_PRECISION = 4


def _clamp(value: float) -> float:
    return round(max(0.0, min(1.0, value)), WEIGHT_PRECISION)


@dataclass
class KeyProgress:
    weight: float = INITIAL_WEIGHT
    attempts: int = 0
    hits: int = 0
    misses: int = 0

    @property
    def accuracy(self) -> float:
        return 100.0 if self.attempts <= 0 else self.hits / self.attempts * 100.0


class AdaptiveEngine:
    def __init__(self, language: str = "en") -> None:
        if language not in ALPHABETS:
            raise ValueError(f"неподдерживаемый язык: {language!r}")
        self.language = language
        self.unlocked: list[str] = list(INITIAL_KEYS[language])
        self.keys: dict[str, KeyProgress] = {
            ch: KeyProgress(weight=INITIAL_WEIGHT) for ch in self.unlocked
        }

    @property
    def weights(self) -> dict[str, float]:
        return {ch: kp.weight for ch, kp in self.keys.items()}

    def next_key(self) -> str | None:
        for ch in FREQUENCY_ORDER[self.language]:
            if ch not in self.keys:
                return ch
        return None

    def weakest_key(self) -> str | None:
        if not self.keys:
            return None
        return min(self.keys, key=lambda ch: self.keys[ch].weight)

    def status(self, ch: str) -> str:
        kp = self.keys.get(ch)
        if kp is None:
            return "default"
        if kp.weight >= UNLOCK_THRESHOLD:
            return "good"
        if kp.weight >= OK_THRESHOLD:
            return "ok"
        return "weak"

    def record(self, expected: str, is_correct: bool) -> None:
        kp = self.keys.get(expected)
        if kp is None:
            return
        kp.attempts += 1
        if is_correct:
            kp.hits += 1
            kp.weight = _clamp(kp.weight + WEIGHT_GAIN)
        else:
            kp.misses += 1
            kp.weight = _clamp(kp.weight - WEIGHT_PENALTY)

    def _ready_to_unlock(self) -> bool:
        return all(
            kp.weight >= UNLOCK_THRESHOLD and kp.attempts >= MIN_ATTEMPTS
            for kp in self.keys.values()
        )

    def try_unlock(self) -> str | None:
        if not self._ready_to_unlock():
            return None
        ch = self.next_key()
        if ch is None:
            return None
        self.keys[ch] = KeyProgress(weight=NEW_KEY_WEIGHT)
        self.unlocked.append(ch)
        return ch

    # --- Сериализация (неделя 7) ---

    def export_rows(self) -> list[dict]:
        """Строки для таблицы key_stats (только открытые клавиши)."""
        return [
            {
                "key": ch,
                "weight": kp.weight,
                "attempts": kp.attempts,
                "hits": kp.hits,
                "misses": kp.misses,
            }
            for ch, kp in self.keys.items()
        ]

    def load_rows(self, rows: Iterable[Mapping]) -> None:
        """Восстановить состояние из строк БД. Пустой список — оставить стартовый набор."""
        loaded: dict[str, KeyProgress] = {}
        for row in rows:
            ch = str(row["key"])
            if ch not in ALPHABETS[self.language]:
                continue
            loaded[ch] = KeyProgress(
                weight=_clamp(float(row["weight"])),
                attempts=max(0, int(row["attempts"])),
                hits=max(0, int(row["hits"])),
                misses=max(0, int(row["misses"])),
            )
        if not loaded:
            return
        # базовые клавиши обязаны присутствовать
        for ch in INITIAL_KEYS[self.language]:
            loaded.setdefault(ch, KeyProgress(weight=INITIAL_WEIGHT))
        self.keys = loaded
        # порядок открытия: сначала базовые, остальные — по частотности
        initial = list(INITIAL_KEYS[self.language])
        freq = FREQUENCY_ORDER[self.language]
        rest = sorted((ch for ch in loaded if ch not in initial), key=freq.index)
        self.unlocked = initial + rest
