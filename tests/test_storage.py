"""Unit-тесты слоя хранения sqlite3 и сериализации прогресса (ТЗ, недели 7–8).

Проверяем три таблицы (settings, key_stats, sessions) и то, что состояние
переживает перезапуск приложения: AdaptiveEngine → export_rows → БД → load_rows.
Каждый тест работает с отдельной временной БД, поэтому порядок тестов не важен.
"""

import pytest

from core.adaptive import AdaptiveEngine, INITIAL_WEIGHT, MIN_ATTEMPTS
from core.generator import FREQUENCY_ORDER, INITIAL_KEYS
from core.storage import Storage


@pytest.fixture()
def store(tmp_path):
    """Изолированная БД во временном каталоге; соединение закрываем после теста."""
    s = Storage(tmp_path / "test.sqlite3")
    yield s
    s.close()


# --- настройки ---


def test_settings_defaults_when_empty(store):
    """Пустая БД (первый запуск) → возвращаются переданные дефолты без изменений."""
    defaults = {"language": "en", "show_keyboard": True, "theme": "dark"}
    assert store.load_settings(defaults) == defaults


def test_settings_roundtrip(store):
    """Сохранённые значения переживают чтение, остальные остаются дефолтными."""
    defaults = {"language": "en", "show_keyboard": True, "theme": "dark"}
    store.save_setting("language", "ru")
    store.save_setting("show_keyboard", False)
    loaded = store.load_settings(defaults)
    assert loaded["language"] == "ru"
    assert loaded["show_keyboard"] is False   # JSON bool, а не строка "False"
    assert loaded["theme"] == "dark"  # не тронут — остался default


def test_settings_ignore_unknown_key(store):
    """Ключи вне defaults игнорируются: старая/чужая БД не ломает настройки."""
    store.save_setting("session_minutes", 3)  # нет в defaults
    loaded = store.load_settings({"language": "en"})
    assert "session_minutes" not in loaded


def test_settings_upsert(store):
    """Повторная запись того же ключа обновляет строку, а не плодит дубликаты."""
    store.save_setting("theme", "light")
    store.save_setting("theme", "contrast")
    assert store.load_settings({"theme": "dark"})["theme"] == "contrast"


# --- прогресс клавиш ---


def test_key_rows_roundtrip(store):
    """Веса и счётчики восстанавливаются точно, набор открытых клавиш сохраняется."""
    engine = AdaptiveEngine("en")
    for _ in range(10):
        engine.record("e", True)
    engine.record("n", False)
    store.save_key_rows("en", engine.export_rows())

    restored = AdaptiveEngine("en")
    restored.load_rows(store.load_key_rows("en"))
    assert restored.weights == engine.weights
    assert restored.keys["e"].attempts == 10
    assert restored.keys["n"].misses == 1
    assert set(restored.unlocked) == set(engine.unlocked)


def test_load_rows_empty_keeps_initial(store):
    """Пустая таблица — не повод стирать стартовый набор клавиш."""
    engine = AdaptiveEngine("ru")
    engine.load_rows(store.load_key_rows("ru"))  # в БД пусто
    assert engine.unlocked == list(INITIAL_KEYS["ru"])
    assert all(kp.weight == INITIAL_WEIGHT for kp in engine.keys.values())


def test_load_rows_reconstructs_unlock_order(store):
    """Порядок открытия восстанавливается: базовые клавиши, далее по частотности.

    В БД лежит неупорядоченный набор строк, поэтому load_rows сортирует
    остальные клавиши по FREQUENCY_ORDER — иначе прогрессия поедет.
    """
    engine = AdaptiveEngine("en")
    # доводим набор до разблокировки двух клавиш
    for _ in range(2):
        for key in list(engine.keys):
            for _ in range(MIN_ATTEMPTS + 30):
                engine.record(key, True)
        engine.try_unlock()
    store.save_key_rows("en", engine.export_rows())

    restored = AdaptiveEngine("en")
    restored.load_rows(store.load_key_rows("en"))
    assert restored.unlocked == engine.unlocked
    # порядок: базовые, затем по частотности
    initial = list(INITIAL_KEYS["en"])
    assert restored.unlocked[:len(initial)] == initial
    rest = restored.unlocked[len(initial):]
    freq = FREQUENCY_ORDER["en"]
    assert rest == sorted(rest, key=freq.index)


def test_key_rows_isolated_per_language(store):
    """Прогресс en и ru живёт раздельно (первичный ключ — language + key)."""
    en = AdaptiveEngine("en")
    en.record("e", True)
    store.save_key_rows("en", en.export_rows())
    assert store.load_key_rows("ru") == []


def test_save_key_rows_replaces_previous(store):
    """Сохранение — это DELETE + INSERT в транзакции: строк ровно столько, сколько клавиш."""
    engine = AdaptiveEngine("en")
    engine.record("e", True)
    store.save_key_rows("en", engine.export_rows())
    engine.record("n", True)
    store.save_key_rows("en", engine.export_rows())
    rows = store.load_key_rows("en")
    assert len(rows) == len(engine.keys)  # не дублируется


# --- история сессий ---


def _add(store, language="en", wpm=40.0, accuracy=95.0):
    """Добавить типовую завершённую сессию (остальные поля фиксированы)."""
    store.add_session(
        language=language, mode="quick", duration=60.0,
        correct=200, net_correct=200, errors=10, backspaces=3,
        wpm=wpm, cpm=wpm * 5, accuracy=accuracy,
    )


def test_sessions_empty(store):
    """До первой тренировки: пустая история, ноль сессий, лучший WPM = 0."""
    assert store.recent_sessions("en") == []
    assert store.session_count("en") == 0
    assert store.best_wpm("en") == 0.0


def test_sessions_add_and_recent(store):
    """recent_sessions отдаёт новые первыми (ORDER BY id DESC) и уважает limit."""
    _add(store, wpm=30.0)
    _add(store, wpm=50.0)
    _add(store, wpm=40.0)
    recent = store.recent_sessions("en", limit=2)
    assert len(recent) == 2
    assert recent[0]["wpm"] == 40.0  # последняя добавленная — первая в выдаче
    assert recent[1]["wpm"] == 50.0
    assert store.session_count("en") == 3
    assert store.best_wpm("en") == 50.0


def test_sessions_isolated_per_language(store):
    """Счётчики и рекорды считаются по языку, а не по всей таблице."""
    _add(store, language="en", wpm=30.0)
    _add(store, language="ru", wpm=99.0)
    assert store.session_count("en") == 1
    assert store.best_wpm("ru") == 99.0
    assert store.best_wpm("en") == 30.0


def test_session_fields_persisted(store):
    """Все поля снимка доезжают до БД без потерь, включая net_correct и ⌫."""
    _add(store, wpm=42.5, accuracy=91.3)
    row = store.recent_sessions("en")[0]
    assert row["mode"] == "quick"
    assert row["net_correct"] == 200
    assert row["backspaces"] == 3
    assert row["wpm"] == pytest.approx(42.5)
    assert row["accuracy"] == pytest.approx(91.3)
    assert row["finished_at"]  # ISO-строка не пустая


# --- персистентность между запусками ---


def test_persistence_across_instances(tmp_path):
    """Имитация перезапуска: закрыли Storage, открыли новый — данные на месте."""
    path = tmp_path / "persist.sqlite3"
    s1 = Storage(path)
    s1.save_setting("language", "ru")
    engine = AdaptiveEngine("en")
    engine.record("e", True)
    s1.save_key_rows("en", engine.export_rows())
    _add(s1, wpm=55.0)
    s1.close()

    s2 = Storage(path)
    assert s2.load_settings({"language": "en"})["language"] == "ru"
    restored = AdaptiveEngine("en")
    restored.load_rows(s2.load_key_rows("en"))
    assert restored.keys["e"].hits == 1
    assert s2.best_wpm("en") == 55.0
    s2.close()
