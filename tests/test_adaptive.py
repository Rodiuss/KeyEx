"""Unit-тесты адаптивного алгоритма: веса уверенности и разблокировка (ТЗ, недели 5–6, 8).

Логика весов: верное нажатие +WEIGHT_GAIN, ошибка −WEIGHT_PENALTY (асимметрия),
значение зажимается в [0, 1]. Новая клавиша открывается, когда ВСЕ открытые
клавиши одновременно добрали уверенность до UNLOCK_THRESHOLD и набрали
MIN_ATTEMPTS нажатий.
"""

import pytest

from core.adaptive import (
    AdaptiveEngine,
    INITIAL_WEIGHT,
    KeyProgress,
    MIN_ATTEMPTS,
    NEW_KEY_WEIGHT,
    UNLOCK_THRESHOLD,
    WEIGHT_GAIN,
    WEIGHT_PENALTY,
)
from core.generator import ALPHABETS, FREQUENCY_ORDER, INITIAL_KEYS, PseudowordGenerator


def _master_all(engine: AdaptiveEngine) -> None:
    """Довести все открытые клавиши до порога (уверенность + минимум нажатий).

    MIN_ATTEMPTS + 30 = 50 верных нажатий: вес 0.5 + 50 * 0.02 упирается в 1.0,
    а attempts заведомо перекрывает минимум — оба условия разблокировки выполнены.
    """
    for key in list(engine.keys):
        for _ in range(MIN_ATTEMPTS + 30):
            engine.record(key, True)


def test_initial_state():
    """Старт: только базовый набор клавиш, у всех вес INITIAL_WEIGHT (0.5)."""
    engine = AdaptiveEngine("en")
    assert engine.unlocked == list(INITIAL_KEYS["en"])
    assert set(engine.weights) == set(INITIAL_KEYS["en"])
    assert all(w == INITIAL_WEIGHT for w in engine.weights.values())


def test_unknown_language_raises():
    """Язык вне ALPHABETS — ошибка сразу, без частично созданного состояния."""
    with pytest.raises(ValueError):
        AdaptiveEngine("de")


def test_correct_slowly_increases_weight():
    """Верное нажатие двигает вес медленно: ровно +WEIGHT_GAIN."""
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    before = engine.weights[key]
    engine.record(key, True)
    assert engine.weights[key] == pytest.approx(before + WEIGHT_GAIN)


def test_error_sharply_decreases_weight():
    """Ошибка роняет вес резко: −WEIGHT_PENALTY, и штраф больше награды.

    При 0.15 / 0.02 одна ошибка «стоит» примерно 7.5 верных нажатий.
    """
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    before = engine.weights[key]
    engine.record(key, False)
    assert engine.weights[key] == pytest.approx(before - WEIGHT_PENALTY)
    assert WEIGHT_PENALTY > WEIGHT_GAIN


def test_weights_clamped_to_0_1():
    """Вес не выходит за границы [0, 1] ни при длинной серии ошибок, ни при успехе."""
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    for _ in range(200):
        engine.record(key, False)
    assert engine.weights[key] == 0.0
    for _ in range(200):
        engine.record(key, True)
    assert engine.weights[key] == 1.0


def test_locked_key_ignored():
    """Нельзя прокачать ещё не открытую клавишу: событие по ней игнорируется."""
    engine = AdaptiveEngine("en")
    engine.record("z", True)
    assert "z" not in engine.weights


def test_no_unlock_before_threshold():
    """Пяти нажатий мало: и уверенность, и минимум попыток ещё не добраны."""
    engine = AdaptiveEngine("en")
    for _ in range(5):
        engine.record(engine.unlocked[0], True)
    assert engine.try_unlock() is None
    assert engine.unlocked == list(INITIAL_KEYS["en"])


def test_unlock_requires_min_attempts():
    """Высокий вес без реальных нажатий не открывает клавишу.

    Защита от пустой статистики: вес можно выставить вручную или из битой БД,
    но условие attempts >= MIN_ATTEMPTS всё равно блокирует разблокировку.
    """
    engine = AdaptiveEngine("en")
    for kp in engine.keys.values():
        kp.weight = 1.0  # уверенность высокая, но нажатий ещё не было
    assert engine.try_unlock() is None


def test_unlock_next_frequency_key():
    """Открывается следующая буква по частотности языка, с весом NEW_KEY_WEIGHT."""
    engine = AdaptiveEngine("en")
    _master_all(engine)
    expected_next = next(ch for ch in FREQUENCY_ORDER["en"] if ch not in engine.keys)
    new_key = engine.try_unlock()
    assert new_key == expected_next
    assert new_key in engine.unlocked
    assert engine.weights[new_key] == NEW_KEY_WEIGHT
    # новая клавиша ниже порога — вторая разблокировка сразу невозможна
    assert engine.try_unlock() is None


def test_unlock_ru_uses_frequency_order():
    """Для русского — свой частотный порядок (не английский и не алфавитный)."""
    engine = AdaptiveEngine("ru")
    _master_all(engine)
    expected_next = next(ch for ch in FREQUENCY_ORDER["ru"] if ch not in engine.keys)
    assert engine.try_unlock() == expected_next


def test_full_alphabet_no_more_unlocks():
    """Алфавит исчерпан: next_key() и try_unlock() возвращают None, без исключений."""
    engine = AdaptiveEngine("en")
    for ch in ALPHABETS["en"]:
        engine.keys[ch] = KeyProgress(weight=1.0, attempts=MIN_ATTEMPTS)
    engine.unlocked = list(ALPHABETS["en"])
    assert engine.next_key() is None
    assert engine.try_unlock() is None


def test_weakest_key_and_status():
    """weakest_key() — минимум веса (фокус тренировки), status() — цвет heatmap."""
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    for _ in range(5):
        engine.record(key, False)
    assert engine.weakest_key() == key
    assert engine.status(key) == "weak"
    assert engine.status("z") == "default"  # закрытая клавиша — серая


def test_engine_weights_bias_generator():
    """Интеграция двух модулей: веса движка реально меняют частоты в генераторе."""
    engine = AdaptiveEngine("en")
    for _ in range(10):
        engine.record("e", False)
    keys = "".join(engine.unlocked)
    uniform = PseudowordGenerator("en", seed=13).generate(keys, count=300)
    biased = PseudowordGenerator("en", seed=13).generate(
        keys, weights=engine.weights, count=300
    )
    assert "".join(biased).count("e") > "".join(uniform).count("e")
