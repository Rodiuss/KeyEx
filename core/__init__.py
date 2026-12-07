"""Ядро PyKeybr-TUI: генерация, метрики, адаптация, хранение (без зависимостей от UI)."""

from core.adaptive import AdaptiveTrainer, KeyProgress
from core.generator import INITIAL_KEYS, PseudowordGenerator, is_phonetic
from core.metrics import KeyStat, SessionMetrics, Snapshot, accuracy, cpm, wpm
from core.storage import Storage, default_db_path

__all__ = [
    "AdaptiveTrainer",
    "KeyProgress",
    "INITIAL_KEYS",
    "PseudowordGenerator",
    "is_phonetic",
    "KeyStat",
    "SessionMetrics",
    "Snapshot",
    "accuracy",
    "cpm",
    "wpm",
    "Storage",
    "default_db_path",
]
