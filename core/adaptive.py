"""Адаптивное обучение: веса уверенности клавиш и прогрессия уровней (ТЗ, недели 5–6).

Алгоритм из ТЗ:
1. Каждой открытой клавише присваивается вес уверенности 0.0–1.0.
2. Верное нажатие медленно повышает вес, ошибка — резко понижает.
3. Генератор получает веса и чаще подставляет слабые клавиши.
4. Когда все открытые клавиши достигли порога — открывается следующая по частотности.

Модуль не зависит от UI и от системного времени: интервал нажатия передаётся снаружи.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from core.generator import ALPHABETS, FREQUENCY_ORDER, INITIAL_KEYS

GROWTH = 0.05                    # прирост веса за верное нажатие
PENALTY = 0.08                   # падение веса за ошибку (≈1.6 верных нажатия)
SLOW_INTERVAL = 1.5              # сек; нажатие медленнее считается «неуверенным»
SLOW_FACTOR = 0.75               # множитель прироста при медленном нажатии
DEFAULT_UNLOCK_THRESHOLD = 0.80
NEW_KEY_WEIGHT = 0.35            # стартовый вес только что открытой клавиши

@dataclass
class KeyProgress:
    """Накопленный прогресс по одной клавише."""

    weight: float = NEW_KEY_WEIGHT
    hits: int = 0
    misses: int = 0

    @property
    def attempts(self) -> int:
        return self.hits + self.misses

    @property
    def accuracy(self) -> float:
        total = self.attempts
        return 100.0 if total == 0 else self.hits / total * 100.0


class AdaptiveTrainer:
    """Состояние обучения для одного языка."""

    def __init__(
        self,
        language: str = "en",
        *,
        unlock_threshold: float = DEFAULT_UNLOCK_THRESHOLD,
        growth: float = GROWTH,
        penalty: float = PENALTY,
    ) -> None:
        if language not in ALPHABETS:
            raise ValueError(f"неподдерживаемый язык: {language!r}")
        self.language = language
        self.unlock_threshold = max(0.0, min(1.0, unlock_threshold))
        self.growth = max(0.0, growth)
        self.penalty = max(0.0, penalty)
        self.frequency_order = [
            key for key in FREQUENCY_ORDER[language] if key in ALPHABETS[language]
        ]
        self.unlocked: list[str] = []
        self.progress: dict[str, KeyProgress] = {}
        for key in INITIAL_KEYS[language]:
            self._unlock(key)

    # --- Обучение ---

    def _unlock(self, key: str) -> None:
        if key in self.progress:
            return
        self.progress[key] = KeyProgress()
        self.unlocked.append(key)
        self.unlocked.sort(key=self.frequency_order.index)

    def observe(
        self, expected: str, is_correct: bool, interval: float | None = None
    ) -> None:
        """Обновить вес клавиши, которую пользователь должен был нажать."""
        key = expected.lower()
        entry = self.progress.get(key)
        if entry is None:
            return  # пробел или закрытая клавиша — не обучаем
        if is_correct:
            entry.hits += 1
            step = self.growth
            if interval is not None and interval > SLOW_INTERVAL:
                step *= SLOW_FACTOR
            entry.weight = min(1.0, entry.weight + step)
        else:
            entry.misses += 1
            entry.weight = max(0.0, entry.weight - self.penalty)

    def maybe_unlock(self) -> str | None:
        """Открыть следующую клавишу, если все текущие достигли порога."""
        if not self.unlocked:
            return None
        if any(self.progress[k].weight < self.unlock_threshold for k in self.unlocked):
            return None
        for key in self.frequency_order:
            if key not in self.progress:
                self._unlock(key)
                return key
        return None

    # --- Представление ---

    def weights(self) -> dict[str, float]:
        """Веса для генератора псевдослов."""
        return {key: entry.weight for key, entry in self.progress.items()}

    def focus_key(self) -> str | None:
        """Самая проблемная открытая клавиша."""
        if not self.unlocked:
            return None
        return min(
            self.unlocked,
            key=lambda k: (self.progress[k].weight, -self.progress[k].misses),
        )

    def locked_keys(self) -> list[str]:
        return [k for k in self.frequency_order if k not in self.progress]

    def next_keys(self, count: int = 5) -> list[str]:
        return self.locked_keys()[:count]

    def heatmap_status(self) -> dict[str, str]:
        """Цветовые статусы для виджета клавиатуры; порог берётся из настроек."""
        good = self.unlock_threshold
        ok = self.unlock_threshold * 0.5
        status: dict[str, str] = {}
        for key in self.frequency_order:
            entry = self.progress.get(key)
            if entry is None:
                status[key] = "default"
            elif entry.weight >= good:
                status[key] = "good"
            elif entry.weight >= ok:
                status[key] = "ok"
            else:
                status[key] = "weak"
        return status

    def level(self) -> int:
        return len(self.unlocked)

    def total_keys(self) -> int:
        return len(self.frequency_order)

    def progress_percent(self) -> float:
        total = self.total_keys()
        return 0.0 if total == 0 else len(self.unlocked) / total * 100.0

    # --- Сериализация ---

    def export_rows(self) -> list[dict]:
        """Строки для таблицы key_stats (хранятся только открытые клавиши)."""
        return [
            {
                "key": key,
                "weight": entry.weight,
                "hits": entry.hits,
                "misses": entry.misses,
                "unlocked": 1,
            }
            for key, entry in self.progress.items()
        ]

    def load_rows(self, rows: Iterable[Mapping]) -> None:
        for row in rows:
            key = str(row["key"])
            if key not in self.frequency_order:
                continue
            self.progress[key] = KeyProgress(
                weight=max(0.0, min(1.0, float(row["weight"]))),
                hits=max(0, int(row["hits"])),
                misses=max(0, int(row["misses"])),
            )
            if key not in self.unlocked:
                self.unlocked.append(key)
        self.unlocked.sort(key=self.frequency_order.index)
        if not self.unlocked:
            for key in INITIAL_KEYS[self.language]:
                self._unlock(key)
