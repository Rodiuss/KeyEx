"""Unit-тесты формул метрик и накопителя сессии (ТЗ, неделя 8)."""

import pytest

from core.metrics import SessionMetrics, accuracy, cpm, format_duration, mean, wpm


def test_wpm_uses_five_char_word():
    assert wpm(250, 60) == pytest.approx(50.0)


def test_cpm():
    assert cpm(300, 60) == pytest.approx(300.0)


def test_zero_elapsed_is_safe():
    assert wpm(100, 0) == 0.0
    assert cpm(100, 0) == 0.0


def test_accuracy_without_input():
    assert accuracy(0, 0) == 100.0


def test_accuracy():
    assert accuracy(90, 10) == pytest.approx(90.0)


def test_mean_empty():
    assert mean([]) == 0.0


def test_format_duration():
    assert format_duration(0) == "0:00"
    assert format_duration(65) == "1:05"
    assert format_duration(-5) == "0:00"


def test_session_counters():
    session = SessionMetrics()
    session.record("a", "a", 100.0)
    session.record("b", "a", 100.5)
    session.record_backspace(100.8, was_correct=False)
    session.record("a", "a", 101.0)
    assert (session.correct, session.errors, session.backspaces) == (2, 1, 1)
    assert session.net_correct == 2

    snap = session.snapshot(160.0)
    assert snap.duration == pytest.approx(60.0)
    assert snap.accuracy == pytest.approx(200 / 3)
    assert snap.cpm == pytest.approx(2.0)


def test_backspace_of_correct_char_rolls_back_progress():
    session = SessionMetrics()
    session.record("a", "a", 0.0)
    session.record_backspace(0.2, was_correct=True)
    session.record("a", "a", 0.4)
    assert session.correct == 2      # оба верных нажатия учтены
    assert session.net_correct == 1  # но позиция текста пройдена одна
    snap = session.snapshot(60.0)
    assert snap.cpm == pytest.approx(1.0)
    assert snap.wpm == pytest.approx(0.2)
    assert snap.accuracy == pytest.approx(100.0)


def test_retype_same_position_does_not_inflate_speed():
    session = SessionMetrics()
    t = 0.0
    for _ in range(20):
        session.record("a", "a", t)
        t += 0.1
        session.record_backspace(t, was_correct=True)
        t += 0.1
    session.record("a", "a", t)
    assert session.correct == 21
    assert session.net_correct == 1
    snap = session.snapshot(60.0)
    assert snap.cpm == pytest.approx(1.0)


def test_wrong_char_not_counted_in_progress():
    session = SessionMetrics()
    session.record("z", "a", 0.0)
    session.record("a", "a", 0.5)
    assert session.net_correct == 1
    assert session.correct == 1
    snap = session.snapshot(60.0)
    assert snap.accuracy == pytest.approx(50.0)
    assert snap.cpm == pytest.approx(1.0)


def test_net_correct_never_negative():
    session = SessionMetrics()
    session.record_backspace(1.0, was_correct=True)
    assert session.net_correct == 0


def test_snapshot_keys_are_copy():
    session = SessionMetrics()
    session.record("a", "a", 1.0)
    snap = session.snapshot(2.0)
    session.record("b", "b", 3.0)
    session.record("a", "a", 4.0)
    assert set(snap.keys) == {"a"}
    assert snap.keys["a"].hits == 1


def test_keystroke_intervals():
    session = SessionMetrics()
    session.record("a", "a", 10.0)
    session.record("b", "b", 10.25)
    session.record("c", "c", 10.75)
    assert session.intervals == pytest.approx([0.25, 0.5])
    assert session.keys["b"].mean_interval == pytest.approx(0.25)
    assert session.keys["c"].mean_interval == pytest.approx(0.5)


def test_key_stats_use_expected_key():
    session = SessionMetrics()
    session.record("x", "a", 1.0)
    session.record("a", "a", 2.0)
    stat = session.keys["a"]
    assert (stat.hits, stat.misses, stat.attempts) == (1, 1, 2)
    assert stat.accuracy == pytest.approx(50.0)
    assert "x" not in session.keys


def test_slowest_key():
    session = SessionMetrics()
    session.record("a", "a", 0.0)
    session.record("b", "b", 0.1)
    session.record("c", "c", 1.0)
    key, interval = session.slowest_key()
    assert key == "c"
    assert interval == pytest.approx(0.9)


def test_not_started_session():
    snap = SessionMetrics().snapshot(50.0)
    assert snap.duration == 0.0
    assert snap.wpm == 0.0
    assert snap.accuracy == 100.0
    assert SessionMetrics().slowest_key() is None


def test_reset():
    session = SessionMetrics()
    session.record("a", "a", 1.0)
    session.reset()
    assert session.correct == 0
    assert session.net_correct == 0
    assert session.started_at is None
    assert session.keys == {}
