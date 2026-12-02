"""Unit-тесты генератора псевдослов (ТЗ, неделя 8)."""

import pytest

from core.generator import INITIAL_KEYS, PseudowordGenerator, is_phonetic


def test_only_allowed_letters():
    gen = PseudowordGenerator("en", seed=42)
    words = gen.generate("enit", count=200)
    assert len(words) == 200
    assert all(set(word) <= set("enit") for word in words)


def test_word_lengths():
    gen = PseudowordGenerator("ru", seed=1)
    words = gen.generate(INITIAL_KEYS["ru"], count=200, min_len=3, max_len=8)
    assert all(3 <= len(word) <= 8 for word in words)


def test_deterministic_with_seed():
    first = PseudowordGenerator("ru", seed=7).generate(INITIAL_KEYS["ru"], count=50)
    second = PseudowordGenerator("ru", seed=7).generate(INITIAL_KEYS["ru"], count=50)
    assert first == second


def test_phonetic_ru():
    words = PseudowordGenerator("ru", seed=3).generate("аоимн", count=150)
    assert all(is_phonetic(word, "ru") for word in words)


def test_phonetic_en():
    words = PseudowordGenerator("en", seed=5).generate("enitr", count=150)
    assert all(is_phonetic(word, "en") for word in words)


def test_no_vowels_fallback():
    """Стартовый набор без гласных не должен ломать генерацию."""
    words = PseudowordGenerator("en", seed=11).generate("fjdk", count=80)
    assert len(words) == 80
    assert all(3 <= len(word) <= 8 for word in words)
    assert all("aaa" not in word and "fff" not in word for word in words)


def test_weak_keys_appear_more_often():
    keys = "enitr"
    uniform = PseudowordGenerator("en", seed=13).generate(keys, count=400)
    biased = PseudowordGenerator("en", seed=13).generate(
        keys, weights={"e": 0.0}, count=400
    )
    assert "".join(biased).count("e") > "".join(uniform).count("e")


def test_generate_text_has_spaces():
    text = PseudowordGenerator("ru", seed=2).generate_text("аоимн", words=10)
    assert len(text.split()) == 10


def test_empty_unlocked_raises():
    with pytest.raises(ValueError):
        PseudowordGenerator("en").generate("")


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        PseudowordGenerator("de")


def test_invalid_lengths_raise():
    with pytest.raises(ValueError):
        PseudowordGenerator("en").generate("enit", min_len=8, max_len=3)
