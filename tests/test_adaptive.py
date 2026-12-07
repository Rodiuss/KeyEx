"""Unit-тесты адаптивного алгоритма (ТЗ, недели 5–6 и 8)."""

import pytest

from core.adaptive import (
    GROWTH,
    PENALTY,
    SLOW_FACTOR,
    AdaptiveTrainer,
)
from core.generator import FREQUENCY_ORDER, INITIAL_KEYS


def test_initial_keys_unlocked():
    trainer = AdaptiveTrainer("ru")
    assert set(trainer.unlocked) == set(INITIAL_KEYS["ru"])
    assert all(p.weight == 0.0 for p in trainer.progress.values())


def test_correct_increases_weight():
    trainer = AdaptiveTrainer("en")
    key = trainer.unlocked[0]
    trainer.observe(key, True)
    assert trainer.progress[key].weight == pytest.approx(GROWTH)
    assert trainer.progress[key].hits == 1


def test_error_drops_weight_sharply():
    trainer = AdaptiveTrainer("en")
    key = trainer.unlocked[0]
    trainer.progress[key].weight = 0.5
    trainer.observe(key, False)
    assert trainer.progress[key].weight == pytest.approx(0.5 - PENALTY)
    assert trainer.progress[key].misses == 1
    assert PENALTY > GROWTH


def test_weight_clamped_to_unit_range():
    trainer = AdaptiveTrainer("en")
    key = trainer.unlocked[0]
    trainer.progress[key].weight = 0.99
    trainer.observe(key, True)
    assert trainer.progress[key].weight == 1.0
    trainer.progress[key].weight = 0.05
    trainer.observe(key, False)
    assert trainer.progress[key].weight == 0.0


def test_slow_press_grows_less():
    fast = AdaptiveTrainer("en")
    slow = AdaptiveTrainer("en")
    key = fast.unlocked[0]
    fast.observe(key, True, interval=0.2)
    slow.observe(key, True, interval=3.0)
    assert slow.progress[key].weight == pytest.approx(GROWTH * SLOW_FACTOR)
    assert fast.progress[key].weight > slow.progress[key].weight


def test_closed_key_ignored():
    trainer = AdaptiveTrainer("en")
    trainer.observe(" ", True)
    trainer.observe("q", True)
    assert " " not in trainer.progress
    assert "q" not in trainer.progress


def test_no_unlock_below_threshold():
    trainer = AdaptiveTrainer("en", unlock_threshold=0.9)
    assert trainer.maybe_unlock() is None


def test_unlock_next_frequency_key():
    trainer = AdaptiveTrainer("en", unlock_threshold=0.9)
    for key in trainer.unlocked:
        trainer.progress[key].weight = 0.95
    before = set(trainer.unlocked)
    new_key = trainer.maybe_unlock()
    expected = next(k for k in FREQUENCY_ORDER["en"] if k not in before)
    assert new_key == expected
    assert new_key in trainer.unlocked
    assert trainer.progress[new_key].weight == 0.0
    # новая клавиша не обучена → повторная разблокировка невозможна
    assert trainer.maybe_unlock() is None


def test_weights_cover_only_unlocked():
    trainer = AdaptiveTrainer("ru")
    assert set(trainer.weights()) == set(trainer.unlocked)


def test_focus_key_is_weakest():
    trainer = AdaptiveTrainer("en")
    weakest = trainer.unlocked[-1]
    for key in trainer.unlocked:
        trainer.progress[key].weight = 0.8
    trainer.progress[weakest].weight = 0.1
    assert trainer.focus_key() == weakest


def test_heatmap_statuses():
    trainer = AdaptiveTrainer("en", unlock_threshold=0.9)
    key = trainer.unlocked[0]
    trainer.progress[key].weight = 0.95
    status = trainer.heatmap_status()
    assert status[key] == "good"
    trainer.progress[key].weight = 0.5
    assert trainer.heatmap_status()[key] == "ok"
    trainer.progress[key].weight = 0.1
    assert trainer.heatmap_status()[key] == "weak"
    assert status["q"] == "default"


def test_progress_percent_and_level():
    trainer = AdaptiveTrainer("en")
    assert trainer.level() == len(INITIAL_KEYS["en"])
    assert trainer.total_keys() == 26
    assert trainer.progress_percent() == pytest.approx(len(INITIAL_KEYS["en"]) / 26 * 100)


def test_export_load_roundtrip():
    trainer = AdaptiveTrainer("ru", unlock_threshold=0.8)
    key = trainer.unlocked[0]
    trainer.observe(key, True)
    trainer.observe(key, False)
    rows = trainer.export_rows()

    restored = AdaptiveTrainer("ru", unlock_threshold=0.8)
    restored.load_rows(rows)
    assert restored.progress[key].weight == pytest.approx(trainer.progress[key].weight)
    assert restored.progress[key].hits == trainer.progress[key].hits
    assert restored.progress[key].misses == trainer.progress[key].misses
    assert set(restored.unlocked) == set(trainer.unlocked)


def test_load_rows_ignores_foreign_keys():
    trainer = AdaptiveTrainer("en")
    trainer.load_rows([{"key": "щ", "weight": 1.0, "hits": 5, "misses": 0}])
    assert "щ" not in trainer.progress


def test_unlocked_sorted_by_frequency():
    trainer = AdaptiveTrainer("en")
    order = FREQUENCY_ORDER["en"]
    assert trainer.unlocked == sorted(trainer.unlocked, key=order.index)


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        AdaptiveTrainer("de")
