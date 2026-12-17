"""Логика игры «ИнфоКвиз» (без tkinter) и хранение таблицы рекордов."""

import json
import os
import random
from datetime import datetime

from questions import QUESTIONS

# Настройки игры
ALL_CATEGORIES = "Все категории"
CATEGORY_NAMES = list(QUESTIONS.keys())
DIFFICULTIES = {"Лёгкий": 30, "Средний": 20, "Сложный": 10}  # секунд на вопрос
QUESTIONS_PER_GAME = 10
START_LIVES = 3

# Правила начисления очков
BASE_POINTS = 10      # за любой правильный ответ
TIME_BONUS_MAX = 10   # максимум за оставшееся время (при мгновенном ответе)
STREAK_STEP = 3       # каждые 3 правильных подряд...
STREAK_BONUS = 5      # ...дают +5 очков

RECORDS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "records.json")
MAX_RECORDS = 10


class Game:
    """Состояние одной партии: вопросы, очки, жизни, серия, подсказки."""

    def __init__(self, player, category, difficulty, seed=None):
        self.player = player
        self.category = category
        self.difficulty = difficulty
        self.time_limit = DIFFICULTIES[difficulty]
        self.rng = random.Random(seed)

        # Собираем пул вопросов и выбираем 10 случайных
        pool = []
        names = CATEGORY_NAMES if category == ALL_CATEGORIES else [category]
        for name in names:
            for q in QUESTIONS[name]:
                pool.append(dict(q, category=name))
        self.questions = self.rng.sample(pool, min(QUESTIONS_PER_GAME, len(pool)))

        self.index = 0
        self.score = 0
        self.lives = START_LIVES
        self.streak = 0
        self.best_streak = 0
        self.correct_count = 0
        self.answered_count = 0
        self.answered = False      # ответ на текущий вопрос уже дан
        self.hidden = []           # индексы вариантов, скрытых подсказкой 50/50
        self.fifty_used = False
        self.skip_used = False

    # --- состояние ---
    @property
    def current(self):
        """Текущий вопрос (словарь) или None, если вопросы закончились."""
        if self.index < len(self.questions):
            return self.questions[self.index]
        return None

    @property
    def total(self):
        return len(self.questions)

    @property
    def is_over(self):
        return self.lives <= 0 or self.index >= len(self.questions)

    @property
    def is_win(self):
        return self.is_over and self.lives > 0

    @property
    def accuracy(self):
        """Процент правильных ответов среди всех данных ответов."""
        if self.answered_count == 0:
            return 0
        return round(self.correct_count * 100 / self.answered_count)

    # --- действия игрока ---
    def answer(self, choice, seconds_left):
        """Принять ответ. choice=None означает, что время вышло.

        Возвращает словарь: correct, timeout, points, streak_bonus.
        """
        question = self.current
        seconds_left = int(max(0, min(seconds_left, self.time_limit)))
        self.answered = True
        self.answered_count += 1
        result = {"correct": choice == question["answer"], "timeout": choice is None,
                  "points": 0, "streak_bonus": 0}

        if result["correct"]:
            self.correct_count += 1
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            result["points"] = BASE_POINTS + TIME_BONUS_MAX * seconds_left // self.time_limit
            if self.streak % STREAK_STEP == 0:
                result["streak_bonus"] = STREAK_BONUS
            self.score += result["points"] + result["streak_bonus"]
        else:
            self.lives -= 1
            self.streak = 0
        return result

    def use_fifty(self):
        """Скрыть два неверных варианта. Возвращает их индексы (или [])."""
        if self.fifty_used or self.answered or self.current is None:
            return []
        wrong = [i for i in range(4) if i != self.current["answer"]]
        self.hidden = self.rng.sample(wrong, 2)
        self.fifty_used = True
        return self.hidden

    def skip(self):
        """Пропустить вопрос без потери жизни. True, если получилось."""
        if self.skip_used or self.answered or self.current is None:
            return False
        self.skip_used = True
        return True

    def advance(self):
        """Перейти к следующему вопросу."""
        self.index += 1
        self.answered = False
        self.hidden = []


class RecordsStorage:
    """Таблица рекордов в JSON-файле. Битый или отсутствующий файл не ломает игру."""

    def __init__(self, path=RECORDS_FILE):
        self.path = path
        self.records = []
        self.load()

    def load(self):
        """Прочитать файл. При ошибке начать с пустой таблицы и пересоздать файл."""
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                raise ValueError("ожидался список")
            self.records = [r for r in data if self._is_valid(r)]
            self._sort()
            if len(self.records) != len(data):  # были лишние или битые записи
                self.save()
        except (OSError, ValueError):  # json.JSONDecodeError - подкласс ValueError
            self.records = []
            self.save()

    @staticmethod
    def _is_valid(record):
        keys = ("name", "score", "category", "difficulty", "date")
        return (isinstance(record, dict) and all(k in record for k in keys)
                and isinstance(record["score"], int))

    def _sort(self):
        self.records.sort(key=lambda r: r["score"], reverse=True)
        del self.records[MAX_RECORDS:]

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.records, f, ensure_ascii=False, indent=2)
        except OSError:
            pass  # нет прав на запись - игра продолжает работать без сохранения

    def best_score(self):
        return self.records[0]["score"] if self.records else 0

    def add(self, name, score, category, difficulty):
        """Добавить результат. Возвращает True, если это новый рекорд."""
        is_record = score > 0 and score > self.best_score()
        self.records.append({
            "name": name,
            "score": score,
            "category": category,
            "difficulty": difficulty,
            "date": datetime.now().strftime("%d.%m.%Y %H:%M"),
        })
        self._sort()
        self.save()
        return is_record

    def clear(self):
        self.records = []
        self.save()
