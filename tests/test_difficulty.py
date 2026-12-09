"""Unit-тесты уровней сложности и их влияния на адаптацию/генерацию.

Пресет — это frozen-dataclass с порогами адаптации, длинами слов и целью
тренировки. Пресет normal обязан совпадать с исходными константами алгоритма,
иначе накопленный прогресс и старые тесты перестанут быть валидными.
"""

import pytest

from core.adaptive import (
    AdaptiveEngine,
    MIN_ATTEMPTS,
    OK_THRESHOLD,
    UNLOCK_THRESHOLD,
    WEIGHT_GAIN,
    WEIGHT_PENALTY,
)
from core.difficulty import DIFFICULTIES, DIFFICULTY_ORDER, get_difficulty
from core.generator import INITIAL_KEYS, PseudowordGenerator


def test_all_presets_present():
    """Словарь пресетов и порядок переключения в настройках согласованы."""
    assert set(DIFFICULTIES) == set(DIFFICULTY_ORDER) == {"easy", "normal", "hard"}


def test_normal_matches_legacy_constants():
    """Обратная совместимость: normal повторяет исходные константы adaptive.py."""
    d = get_difficulty("normal")
    assert d.unlock_threshold == UNLOCK_THRESHOLD
    assert d.ok_threshold == OK_THRESHOLD
    assert d.min_attempts == MIN_ATTEMPTS
    assert d.weight_gain == WEIGHT_GAIN
    assert d.weight_penalty == WEIGHT_PENALTY


def test_default_engine_uses_normal():
    """Движок без явной сложности стартует на normal."""
    assert AdaptiveEngine("en").difficulty == get_difficulty("normal")


def test_unknown_falls_back_to_normal():
    """Битое значение из БД не должно ронять приложение — тихий откат на normal."""
    normal = get_difficulty("normal")
    assert get_difficulty("nightmare") == normal
    assert get_difficulty(None) == normal
    assert get_difficulty("") == normal


def test_name_case_insensitive():
    """Имя пресета нормализуется по регистру."""
    assert get_difficulty("HARD").name == "hard"


def test_presets_are_ordered_by_difficulty():
    """Монотонность: от easy к hard требования строже, а шаг роста веса меньше."""
    e, n, h = (get_difficulty(k) for k in ("easy", "normal", "hard"))
    assert e.unlock_threshold < n.unlock_threshold < h.unlock_threshold
    assert e.min_attempts < n.min_attempts < h.min_attempts
    assert e.weight_gain > n.weight_gain > h.weight_gain
    assert e.weight_penalty < n.weight_penalty < h.weight_penalty
    assert e.target_accuracy < n.target_accuracy < h.target_accuracy
    assert e.target_min_chars < n.target_min_chars < h.target_min_chars
    assert e.max_len < n.max_len < h.max_len


def _rounds_to_unlock(name: str) -> int | None:
    """Сколько «проходов» по всем клавишам нужно до первой разблокировки.

    Один проход = по одному верному нажатию на каждую открытую клавишу.
    None означает, что за 200 проходов порог так и не набран.
    """
    engine = AdaptiveEngine("en", difficulty=get_difficulty(name))
    for round_no in range(1, 201):
        for key in list(engine.keys):
            engine.record(key, True)
        if engine.try_unlock() is not None:
            return round_no
    return None


def test_easy_unlocks_sooner_than_hard():
    """Сложность реально влияет на темп обучения, а не только на подписи в UI.

    Полезно помнить: вес растёт в среднем лишь при точности выше
    penalty / (gain + penalty) — примерно 77 % (easy), 88 % (normal), 94 % (hard).
    """
    easy, normal, hard = (_rounds_to_unlock(k) for k in ("easy", "normal", "hard"))
    assert easy is not None and normal is not None and hard is not None
    assert easy < normal < hard


def test_set_difficulty_preserves_progress():
    """Смена сложности меняет только пороги: веса, попытки и набор клавиш целы."""
    engine = AdaptiveEngine("en", difficulty=get_difficulty("easy"))
    for _ in range(5):
        engine.record("e", True)
    weight, attempts = engine.weights["e"], engine.keys["e"].attempts
    unlocked = list(engine.unlocked)
    engine.set_difficulty(get_difficulty("hard"))
    assert engine.difficulty.name == "hard"
    assert engine.weights["e"] == weight
    assert engine.keys["e"].attempts == attempts
    assert engine.unlocked == unlocked


def test_status_depends_on_difficulty():
    """Один и тот же вес красится по-разному: пороги good/ok берутся из пресета."""
    engine = AdaptiveEngine("en")
    engine.keys["e"].weight = 0.85
    engine.set_difficulty(get_difficulty("easy"))    # порог good = 0.80
    assert engine.status("e") == "good"
    engine.set_difficulty(get_difficulty("normal"))  # порог good = 0.90
    assert engine.status("e") == "ok"
    engine.set_difficulty(get_difficulty("hard"))    # порог good = 0.95
    assert engine.status("e") == "ok"


@pytest.mark.parametrize("name", DIFFICULTY_ORDER)
def test_generator_respects_word_lengths(name):
    """Для каждого пресета генератор выдерживает его диапазон длин слов."""
    d = get_difficulty(name)
    gen = PseudowordGenerator("en", weak_bias=d.weak_bias, seed=7)
    words = gen.generate(
        INITIAL_KEYS["en"], count=60, min_len=d.min_len, max_len=d.max_len
    )
    assert all(d.min_len <= len(w) <= d.max_len for w in words)


def test_hard_words_are_longer_on_average():
    """На hard слова в среднем длиннее — тренировка ближе к реальному тексту."""
    e, h = get_difficulty("easy"), get_difficulty("hard")
    we = PseudowordGenerator("en", seed=5).generate(
        "enit", count=200, min_len=e.min_len, max_len=e.max_len
    )
    wh = PseudowordGenerator("en", seed=5).generate(
        "enit", count=200, min_len=h.min_len, max_len=h.max_len
    )
    assert sum(map(len, wh)) / len(wh) > sum(map(len, we)) / len(we)
