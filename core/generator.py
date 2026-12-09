"""Генератор фонетических псевдослов на цепях Маркова.

Модель: символьная цепь Маркова с backoff-порядками 1..order, обучаемая на
встроенном корпусе частых слов языка. Генерация ограничена набором открытых
клавиш, а вероятности переходов домножаются на «слабость» клавиши
(1 - уверенность), поэтому проблемные символы встречаются чаще.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from typing import Iterable, Mapping

# --- Данные языков ----------------------------------------------------------

ALPHABETS = {
    "en": "abcdefghijklmnopqrstuvwxyz",
    "ru": "абвгдежзийклмнопрстуфхцчшщъыьэюя",  # без «ё»
}

VOWELS = {
    "en": "aeiouy",
    "ru": "аеиоуыэюя",
}

# Порядок разблокировки клавиш — по частотности в языке
FREQUENCY_ORDER = {
    "en": "etaoinshrdlcumwfgypbvkjxqz",
    "ru": "оеаинтсрвлкмдпуяызьбгчйхжшюцщэфъ",
}

# Стартовые наборы уровня 1
INITIAL_KEYS = {
    "en": "enit",
    "ru": "аоимн",
}

# Запреты на нечитаемые сочетания
BAD_START = {"en": "", "ru": "ъьы"}
BAD_END = {"en": "q", "ru": "ъ"}
BAD_PAIRS = {
    "en": ("qq", "jq", "qk", "qw", "qx", "yy", "jj", "ww", "vv", "hh"),
    "ru": ("ъъ", "ьь", "ыы", "ъы", "ыъ", "ьъ", "йй", "йа", "йэ", "йы", "йу"),
}

# Обучающий корпус: частые слова + слова с типичной слоговой структурой
_CORPUS = {
    "en": """
    the be to of and a in that have i it for not on with he as you do at this
    but his by from they we say her she or an will my one all would there their
    what so up out if about who get which go me when make can like time no just
    him know take people into year your good some could them see other than then
    now look only come its over think also back after use two how our work first
    well way even new want because any these give day most us man find here thing
    tell very much before through life still little world great own under never
    last same another should house while three high place small large next early
    young important few public bad able water light word night really mother
    father friend school family student teacher number letter answer reason
    motion nation signal pattern memory practice language simple system
    quick question quiet zone zero puzzle
    """,
    "ru": """
    и в не на я что он с как а то все она так его но да ты к у же вы за бы по
    только ее мне было вот от меня еще нет о из ему теперь когда даже ну вдруг
    ли если уже или ни быть был него до вас опять уж вам сказал ведь там потом
    себя ничего ей может они тут где есть надо ней для мы тебя их чем была сам
    чтоб без будто человек чего раз тоже себе под жизнь будет ж тогда кто этот
    говорил того потому этого какой совсем ним здесь этом один почти мой тем
    чтобы нее кажется сейчас были куда зачем сказать всех никогда сегодня можно
    при наконец два об другой хоть после над больше тот через эти нас про всего
    них какая много разве сказала три эту моя впрочем хорошо свою этой перед
    иногда лучше чуть том нельзя такой им более всегда конечно всю между вода
    слово ночь школа семья друг время рука голова окно дорога город работа
    память язык система сигнал упражнение точность скорость клавиша тренер
    форма файл съезд объезд подъезд
    """,
}


def is_phonetic(word: str, language: str) -> bool:
    """Проверка читаемости: нет 3+ гласных/согласных подряд и запрещённых сочетаний."""
    if language not in ALPHABETS:
        raise ValueError(f"неподдерживаемый язык: {language!r}")
    if not word:
        return False
    vowels = set(VOWELS[language])
    run = 1
    for i in range(1, len(word)):
        if (word[i] in vowels) == (word[i - 1] in vowels):
            run += 1
            if run >= 3:
                return False
        else:
            run = 1
    if word[0] in BAD_START[language]:
        return False
    if word[-1] in BAD_END[language]:
        return False
    return not any(pair in word for pair in BAD_PAIRS[language])


class PseudowordGenerator:
    """Генератор псевдослов для одного языка."""

    def __init__(
        self,
        language: str = "en",
        *,
        order: int = 2,
        weak_bias: float = 2.0,
        attempts: int = 12,
        seed: int | None = None,
    ) -> None:
        if language not in ALPHABETS:
            raise ValueError(f"неподдерживаемый язык: {language!r}")
        if order < 1:
            raise ValueError("порядок цепи должен быть >= 1")
        self.language = language
        self.order = order
        self.weak_bias = max(0.0, weak_bias)
        self.attempts = max(1, attempts)
        self.vowels = set(VOWELS[language])
        self._rng = random.Random(seed)
        self._transitions: dict[str, Counter] = defaultdict(Counter)
        self._unigram: Counter = Counter()
        self._train()

    # --- Модель ---

    def _train(self) -> None:
        for word in _CORPUS[self.language].split():
            padded = "^" * self.order + word + "$"
            for ch in word:
                self._unigram[ch] += 1
            for i in range(self.order, len(padded)):
                # Обучаем ВСЕ порядки 1..order, иначе backoff в _next_char
                # никогда не найдёт укороченный контекст.
                for k in range(1, self.order + 1):
                    self._transitions[padded[i - k:i]][padded[i]] += 1

    def _pick(self, candidates: dict[str, float], weights: Mapping[str, float]) -> str:
        """Взвешенный выбор: низкая уверенность → выше шанс выпадения."""
        scored: list[tuple[str, float]] = []
        total = 0.0
        for ch, freq in candidates.items():
            confidence = max(0.0, min(1.0, weights.get(ch, 1.0)))
            score = freq * (1.0 + self.weak_bias * (1.0 - confidence))
            scored.append((ch, score))
            total += score
        point = self._rng.uniform(0.0, total)
        acc = 0.0
        for ch, score in scored:
            acc += score
            if point <= acc:
                return ch
        return scored[-1][0]

    def _next_char(
        self, context: str, allowed: str, weights: Mapping[str, float]
    ) -> str:
        # Полный контекст → укороченный → частоты букв
        for order in range(self.order, 0, -1):
            counts = self._transitions.get(context[-order:])
            if not counts:
                continue
            candidates = {ch: n for ch, n in counts.items() if ch in allowed}
            if candidates:
                return self._pick(candidates, weights) # type: ignore
        return self._pick({ch: self._unigram.get(ch, 1) for ch in allowed}, weights)

    # --- Генерация ---

    def _markov_word(
        self, allowed: str, weights: Mapping[str, float], target: int
    ) -> str:
        context = "^" * self.order
        word = ""
        while len(word) < target:
            ch = self._next_char(context, allowed, weights)
            word += ch
            context += ch
        return word

    def _syllable_word(self, allowed: str, target: int) -> str:
        """Запасной вариант: сборка по слоговому шаблону СГСГ…"""
        vowels = [c for c in allowed if c in self.vowels]
        consonants = [c for c in allowed if c not in self.vowels]
        if vowels and consonants:
            pattern = ("cv" * (target // 2 + 1))[:target]
            return "".join(
                self._rng.choice(vowels if p == "v" else consonants) for p in pattern
            )
        word = ""
        while len(word) < target:
            pool = [
                c for c in allowed
                if not (len(word) >= 2 and word[-1] == word[-2] == c)
            ]
            word += self._rng.choice(pool or list(allowed))
        return word

    def _acceptable(self, word: str, has_vowels: bool) -> bool:
        if has_vowels:
            if not any(c in self.vowels for c in word):
                return False
            return is_phonetic(word, self.language)
        # В наборе нет гласных — фонетика невозможна,
        # ограничиваемся запретом трёх одинаковых символов подряд.
        return not any(
            word[i] == word[i - 1] == word[i - 2] for i in range(2, len(word))
        )

    def generate(
        self,
        unlocked: Iterable[str],
        weights: Mapping[str, float] | None = None,
        *,
        count: int = 1,
        min_len: int = 3,
        max_len: int = 8,
    ) -> list[str]:
        """Сгенерировать `count` псевдослов из открытых клавиш."""
        allowed = "".join(sorted(set(unlocked) & set(ALPHABETS[self.language])))
        if not allowed:
            raise ValueError("нет доступных клавиш для генерации")
        if not 2 <= min_len <= max_len:
            raise ValueError("требуется 2 <= min_len <= max_len")

        weights = dict(weights or {})
        has_vowels = any(c in self.vowels for c in allowed)
        result: list[str] = []
        for _ in range(max(0, count)):
            word = self._one_word(allowed, weights, min_len, max_len, has_vowels)
            if result and word == result[-1]:
                word = self._one_word(allowed, weights, min_len, max_len, has_vowels)
            result.append(word)
        return result

    def _one_word(
        self,
        allowed: str,
        weights: Mapping[str, float],
        min_len: int,
        max_len: int,
        has_vowels: bool,
    ) -> str:
        target = self._rng.randint(min_len, max_len)
        for _ in range(self.attempts):
            word = self._markov_word(allowed, weights, target)
            if self._acceptable(word, has_vowels):
                return word
        return self._syllable_word(allowed, target)

    def generate_text(
        self,
        unlocked: Iterable[str],
        weights: Mapping[str, float] | None = None,
        *,
        words: int = 40,
        min_len: int = 3,
        max_len: int = 8,
    ) -> str:
        """Готовая строка для экрана тренировки."""
        return " ".join(
            self.generate(unlocked, weights, count=words, min_len=min_len, max_len=max_len)
        )
