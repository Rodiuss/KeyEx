"""Ядро PyKeybr-TUI: генерация псевдослов и подсчёт метрик (без зависимостей от UI)."""

from core.generator import INITIAL_KEYS, PseudowordGenerator, is_phonetic
from core.metrics import KeyStat, SessionMetrics, Snapshot, accuracy, cpm, wpm

__all__ = [
    "INITIAL_KEYS",
    "PseudowordGenerator",
    "is_phonetic",
    "KeyStat",
    "SessionMetrics",
    "Snapshot",
    "accuracy",
    "cpm",
    "wpm",
]
