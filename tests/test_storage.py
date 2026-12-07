"""Интеграционные тесты sqlite3-хранилища (ТЗ, недели 7–8)."""

import pytest

from core.adaptive import AdaptiveTrainer
from core.metrics import accuracy as accuracy_of
from core.metrics import cpm as cpm_of
from core.metrics import wpm as wpm_of
from core.storage import Storage


@pytest.fixture
def storage(tmp_path):
    store = Storage(tmp_path / "progress.db")
    yield store
    store.close()


def _session(**overrides):
    """Согласованная сессия: wpm/cpm/accuracy выводятся из символов и времени."""
    payload = dict(
        language="en", mode="quick", duration=60.0,
        correct=216, errors=9, backspaces=4,
    )
    payload.update(overrides)
    payload["wpm"] = wpm_of(payload["correct"], payload["duration"])
    payload["cpm"] = cpm_of(payload["correct"], payload["duration"])
    payload["accuracy"] = accuracy_of(payload["correct"], payload["errors"])
    return payload


def test_enabled(storage):
    assert storage.enabled
    assert storage.error is None


def test_settings_roundtrip_preserves_types(storage):
    settings = {"language": "ru", "show_keyboard": False, "target_accuracy": 95}
    storage.save_settings(settings)
    loaded = storage.load_settings()
    assert loaded == settings
    assert loaded["show_keyboard"] is False
    assert isinstance(loaded["target_accuracy"], int)


def test_settings_upsert(storage):
    storage.save_settings({"theme": "dark"})
    storage.save_settings({"theme": "light"})
    assert storage.load_settings()["theme"] == "light"


def test_empty_storage_defaults(storage):
    assert storage.load_settings() == {}
    assert storage.recent_sessions() == []
    assert storage.session_series() == []
    assert storage.daily_stats() == []
    assert storage.load_key_progress("en") == []
    totals = storage.totals()
    assert totals["sessions"] == 0
    assert totals["avg_wpm"] == 0.0


def test_totals_weighted_by_volume(storage):
    storage.save_session(**_session())                              # 216/9 за 60 с
    storage.save_session(**_session(correct=180, errors=20))        # 180/20 за 60 с
    totals = storage.totals()
    assert totals["sessions"] == 2
    assert totals["total_time"] == pytest.approx(120.0)
    # общий WPM = 396 символов / 5 / 2 минуты
    assert totals["avg_wpm"] == pytest.approx(39.6)
    # общая точность = 396 / 425
    assert totals["avg_accuracy"] == pytest.approx(396 / 425 * 100)
    assert totals["best_wpm"] == pytest.approx(43.2)


def test_daily_wpm_not_skewed_by_short_session(storage):
    """Короткая быстрая сессия не должна завышать WPM дня."""
    storage.save_session(**_session(correct=216, duration=60.0))    # 43.2 WPM
    storage.save_session(**_session(correct=540, duration=180.0))   # 36.0 WPM
    daily = storage.daily_stats()
    assert len(daily) == 1
    assert daily[0]["sessions"] == 2
    # взвешенно: 756 / 5 / 4 мин = 37.8, а не среднее арифметическое 39.6
    assert daily[0]["wpm"] == pytest.approx(37.8)
    assert daily[0]["wpm"] != pytest.approx((43.2 + 36.0) / 2)


def test_daily_accuracy_weighted(storage):
    storage.save_session(**_session(correct=99, errors=1))          # 99%
    storage.save_session(**_session(correct=100, errors=100))       # 50%
    daily = storage.daily_stats()
    # 199 / 300 = 66.3%, а не (99 + 50) / 2 = 74.5%
    assert daily[0]["accuracy"] == pytest.approx(199 / 300 * 100)


def test_session_series_oldest_first(storage):
    storage.save_session(**_session(correct=100))
    storage.save_session(**_session(correct=200))
    series = storage.session_series(limit=14)
    assert [row["correct"] for row in series] == [100, 200]


def test_recent_sessions_newest_first(storage):
    storage.save_session(**_session(correct=100))
    storage.save_session(**_session(correct=200))
    assert storage.recent_sessions(limit=1)[0]["correct"] == 200


def test_key_progress_roundtrip(storage):
    trainer = AdaptiveTrainer("ru")
    key = trainer.unlocked[0]
    trainer.observe(key, True)
    trainer.observe(key, False)
    storage.save_key_progress("ru", trainer.export_rows())

    restored = AdaptiveTrainer("ru")
    restored.load_rows(storage.load_key_progress("ru"))
    assert restored.progress[key].hits == 1
    assert restored.progress[key].misses == 1
    assert restored.progress[key].weight == pytest.approx(trainer.progress[key].weight)


def test_key_progress_isolated_by_language(storage):
    storage.save_key_progress("en", AdaptiveTrainer("en").export_rows())
    assert storage.load_key_progress("ru") == []


def test_reset_progress_keeps_settings(storage):
    storage.save_settings({"theme": "light"})
    storage.save_session(**_session())
    storage.save_key_progress("en", AdaptiveTrainer("en").export_rows())
    storage.reset_progress()
    assert storage.recent_sessions() == []
    assert storage.load_key_progress("en") == []
    assert storage.load_settings()["theme"] == "light"


def test_persistence_across_connections(tmp_path):
    path = tmp_path / "progress.db"
    with Storage(path) as first:
        first.save_settings({"language": "ru"})
        first.save_session(**_session())
    with Storage(path) as second:
        assert second.load_settings()["language"] == "ru"
        assert second.totals()["sessions"] == 1


def test_degrades_when_path_unusable(tmp_path):
    broken = Storage(tmp_path)          # путь указывает на каталог
    assert not broken.enabled
    assert broken.error is not None
    assert broken.load_settings() == {}
    assert broken.save_session(**_session()) is None
    broken.save_settings({"theme": "dark"})
    broken.save_key_progress("en", [])
    assert broken.totals()["sessions"] == 0
    broken.close()
