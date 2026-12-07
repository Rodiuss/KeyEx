"""Unit-тесты адаптивного алгоритма: веса уверенности и разблокировка (ТЗ, недели 5–6, 8)."""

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
    """Довести все открытые клавиши до порога (уверенность + минимум нажатий)."""
    for key in list(engine.keys):
        for _ in range(MIN_ATTEMPTS + 30):
            engine.record(key, True)


def test_initial_state():
    engine = AdaptiveEngine("en")
    assert engine.unlocked == list(INITIAL_KEYS["en"])
    assert set(engine.weights) == set(INITIAL_KEYS["en"])
    assert all(w == INITIAL_WEIGHT for w in engine.weights.values())


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        AdaptiveEngine("de")


def test_correct_slowly_increases_weight():
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    before = engine.weights[key]
    engine.record(key, True)
    assert engine.weights[key] == pytest.approx(before + WEIGHT_GAIN)


def test_error_sharply_decreases_weight():
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    before = engine.weights[key]
    engine.record(key, False)
    assert engine.weights[key] == pytest.approx(before - WEIGHT_PENALTY)
    assert WEIGHT_PENALTY > WEIGHT_GAIN


def test_weights_clamped_to_0_1():
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    for _ in range(200):
        engine.record(key, False)
    assert engine.weights[key] == 0.0
    for _ in range(200):
        engine.record(key, True)
    assert engine.weights[key] == 1.0


def test_locked_key_ignored():
    engine = AdaptiveEngine("en")
    engine.record("z", True)
    assert "z" not in engine.weights


def test_no_unlock_before_threshold():
    engine = AdaptiveEngine("en")
    for _ in range(5):
        engine.record(engine.unlocked[0], True)
    assert engine.try_unlock() is None
    assert engine.unlocked == list(INITIAL_KEYS["en"])


def test_unlock_requires_min_attempts():
    engine = AdaptiveEngine("en")
    for kp in engine.keys.values():
        kp.weight = 1.0  # уверенность высокая, но нажатий ещё не было
    assert engine.try_unlock() is None


def test_unlock_next_frequency_key():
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
    engine = AdaptiveEngine("ru")
    _master_all(engine)
    expected_next = next(ch for ch in FREQUENCY_ORDER["ru"] if ch not in engine.keys)
    assert engine.try_unlock() == expected_next


def test_full_alphabet_no_more_unlocks():
    engine = AdaptiveEngine("en")
    for ch in ALPHABETS["en"]:
        engine.keys[ch] = KeyProgress(weight=1.0, attempts=MIN_ATTEMPTS)
    engine.unlocked = list(ALPHABETS["en"])
    assert engine.next_key() is None
    assert engine.try_unlock() is None


def test_weakest_key_and_status():
    engine = AdaptiveEngine("en")
    key = engine.unlocked[0]
    for _ in range(5):
        engine.record(key, False)
    assert engine.weakest_key() == key
    assert engine.status(key) == "weak"
    assert engine.status("z") == "default"


def test_engine_weights_bias_generator():
    engine = AdaptiveEngine("en")
    for _ in range(10):
        engine.record("e", False)
    keys = "".join(engine.unlocked)
    uniform = PseudowordGenerator("en", seed=13).generate(keys, count=300)
    biased = PseudowordGenerator("en", seed=13).generate(
        keys, weights=engine.weights, count=300
    )
    assert "".join(biased).count("e") > "".join(uniform).count("e")
