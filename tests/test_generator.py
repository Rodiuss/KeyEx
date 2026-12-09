"""Unit-тесты генератора псевдослов (ТЗ, неделя 8).

Что проверяем:
* в текст попадают ТОЛЬКО открытые клавиши (иначе адаптация теряет смысл);
* длины слов и детерминизм по seed;
* фонетическую читаемость (is_phonetic) и запасной слоговый алгоритм;
* перекос вероятностей в «слабые» клавиши (weak_bias);
* защитные ValueError на некорректных аргументах.

core.generator не зависит от UI и системного времени — Textual не нужен.
"""

import pytest

from core.generator import INITIAL_KEYS, PseudowordGenerator, is_phonetic


def test_only_allowed_letters():
    """Закрытые клавиши не должны просачиваться в текст."""
    gen = PseudowordGenerator("en", seed=42)
    words = gen.generate("enit", count=200)
    assert len(words) == 200
    # каждое слово — подмножество открытых клавиш
    assert all(set(word) <= set("enit") for word in words)


def test_word_lengths():
    """Длины слов держатся в заданном диапазоне (его задаёт пресет сложности)."""
    gen = PseudowordGenerator("ru", seed=1)
    words = gen.generate(INITIAL_KEYS["ru"], count=200, min_len=3, max_len=8)
    assert all(3 <= len(word) <= 8 for word in words)


def test_deterministic_with_seed():
    """Одинаковый seed → одинаковая последовательность: баги воспроизводимы."""
    first = PseudowordGenerator("ru", seed=7).generate(INITIAL_KEYS["ru"], count=50)
    second = PseudowordGenerator("ru", seed=7).generate(INITIAL_KEYS["ru"], count=50)
    assert first == second


def test_phonetic_ru():
    """Каждое слово проходит фильтр читаемости.

    is_phonetic запрещает 3+ гласных/согласных подряд, а также запрещённые
    начала, концы и пары символов (BAD_START / BAD_END / BAD_PAIRS).
    """
    words = PseudowordGenerator("ru", seed=3).generate("аоимн", count=150)
    assert all(is_phonetic(word, "ru") for word in words)


def test_phonetic_en():
    """То же для английского набора (есть и гласные, и согласные)."""
    words = PseudowordGenerator("en", seed=5).generate("enitr", count=150)
    assert all(is_phonetic(word, "en") for word in words)


def test_no_vowels_fallback():
    """Стартовый набор без гласных не должен ломать генерацию.

    Фонетика невозможна → работает запасной алгоритм, который запрещает
    лишь три одинаковых символа подряд.
    """
    words = PseudowordGenerator("en", seed=11).generate("fjdk", count=80)
    assert len(words) == 80
    assert all(3 <= len(word) <= 8 for word in words)
    assert all("aaa" not in word and "fff" not in word for word in words)


def test_weak_keys_appear_more_often():
    """Перекос в слабые клавиши: score = freq * (1 + weak_bias * (1 - confidence)).

    При confidence=0 и weak_bias=2 частота буквы утраивается, поэтому «e»
    в biased-выборке обязана встретиться чаще, чем в равномерной.
    """
    keys = "enitr"
    uniform = PseudowordGenerator("en", seed=13).generate(keys, count=400)
    biased = PseudowordGenerator("en", seed=13).generate(
        keys, weights={"e": 0.0}, count=400
    )
    assert "".join(biased).count("e") > "".join(uniform).count("e")


def test_generate_text_has_spaces():
    """generate_text() — готовая строка для экрана: ровно `words` слов через пробел."""
    text = PseudowordGenerator("ru", seed=2).generate_text("аоимн", words=10)
    assert len(text.split()) == 10


def test_empty_unlocked_raises():
    """Пустой набор открытых клавиш — ошибка вызывающего кода, а не пустой текст."""
    with pytest.raises(ValueError):
        PseudowordGenerator("en").generate("")


def test_unknown_language_raises():
    """Неподдерживаемый язык отсекается сразу в конструкторе."""
    with pytest.raises(ValueError):
        PseudowordGenerator("de")


def test_invalid_lengths_raise():
    """min_len > max_len — некорректный диапазон, генератор не должен угадывать."""
    with pytest.raises(ValueError):
        PseudowordGenerator("en").generate("enit", min_len=8, max_len=3)
