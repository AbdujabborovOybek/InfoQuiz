"""ИнфоКвиз - викторина по информатике.

Точка входа: python InfoQuiz.py
Все экраны находятся в одном окне. Каждый экран - холст ui.Screen
цвета школьной доски, на котором нарисованы текст, кнопки и плитки.
"""

import math
import tkinter as tk

import icons
import widgets as ui
from sounds import SoundPlayer
from splash import show_splash
from game import (Game, RecordsStorage, ALL_CATEGORIES, CATEGORY_NAMES,
                  DIFFICULTIES, QUESTIONS_PER_GAME, START_LIVES)

WIDTH, HEIGHT = 800, 600
TICK_MS = 100            # шаг таймера в миллисекундах

# Значок для каждой категории (экран настроек и строка над вопросом)
CATEGORY_ICONS = {
    ALL_CATEGORIES: icons.draw_stack,
    "Алгоритмы": icons.draw_flowchart,
    "Python": icons.draw_braces,
    "Компьютерные сети": icons.draw_nodes,
    "Базы данных": icons.draw_cylinder,
}

RULES_INTRO = "В каждой игре нужно ответить на 10 случайных вопросов по информатике."
RULES = [
    (icons.draw_heart, "У вас 3 жизни. Неверный ответ или истёкшее время отнимает одну жизнь."),
    (icons.draw_plus, "За правильный ответ: 10 очков + бонус до 10 очков за оставшееся время."),
    (icons.draw_flame, "Каждые 3 правильных ответа подряд дают ещё +5 очков."),
    (icons.draw_fifty, "Подсказка «50/50» убирает два неверных варианта (один раз за игру)."),
    (icons.draw_skip, "Кнопка «Пропустить» пропускает вопрос без потери жизни (один раз за игру)."),
    (icons.draw_flag, "Игра заканчивается, когда вопросы закончились или потеряны все жизни."),
    (icons.draw_trophy, "Лучшие результаты попадают в таблицу рекордов."),
]

# Меловые «каракули» на доске главного меню: текст, x, y, наклон
DOODLES = [
    ("O(n log n)", 118, 92, 8), ("while True:", 112, 300, -6), ("0110 1011", 110, 500, 4),
    ("SELECT *", 690, 96, -7), ("{ }", 700, 300, 6), ("TCP/IP", 692, 500, -4),
]


class InfoQuizApp:
    """Главное окно приложения: хранит игру, рекорды и переключает экраны."""

    def __init__(self, root, records_path=None, sound=True):
        self.root = root
        self.root.title("ИнфоКвиз")
        self.root.configure(bg=ui.BOARD)
        self.root.resizable(False, False)
        ui.setup_fonts(root)
        self._center_window()
        self.root.protocol("WM_DELETE_WINDOW", self.exit_app)

        self.records = RecordsStorage(records_path) if records_path else RecordsStorage()
        self.sound = SoundPlayer(sound)   # sound=False - тишина (тесты, скриншоты)
        self.name_var = tk.StringVar()
        self.category_var = tk.StringVar(value=ALL_CATEGORIES)
        self.difficulty_var = tk.StringVar(value="Средний")
        # Карточки экрана настроек следят за переменными выбора
        self.category_var.trace_add("write", lambda *args: self._sync_setup())
        self.difficulty_var.trace_add("write", lambda *args: self._sync_setup())

        self.game = None
        self.screen = None         # текущий холст-экран
        self.screen_name = ""
        self.dialog = None         # открытый диалог или None
        self.timer_id = None       # id отложенного вызова root.after
        self.time_left = 0.0
        self.last_is_record = False
        self.answer_buttons = []
        self.message_text = ""     # текст итога ответа (для проверок)

        # Клавиатура: Enter - главное действие, Esc - закрыть диалог, 1-4 - ответ
        self.root.bind("<Return>", self._on_return)
        self.root.bind("<Escape>", self._on_escape)
        for i in range(4):
            self.root.bind(str(i + 1), lambda e, i=i: self._on_digit(i))

        self.show_menu()

    # ------------------------------------------------------------ служебное
    def _center_window(self):
        x = (self.root.winfo_screenwidth() - WIDTH) // 2
        y = (self.root.winfo_screenheight() - HEIGHT) // 2
        self.root.geometry(f"{WIDTH}x{HEIGHT}+{max(x, 0)}+{max(y, 0)}")

    def _new_screen(self, name):
        """Остановить таймер, закрыть диалог, заменить экран новым пустым."""
        self.pause_timer()
        self.dialog = None
        if self.screen is not None:
            self.screen.destroy()
        self.screen = ui.Screen(self.root, WIDTH, HEIGHT, self.sound)
        self.screen.pack(fill="both", expand=True)
        self.screen_name = name
        return self.screen

    def _title(self, text, y=54):
        """Заголовок экрана мелом по центру."""
        self.screen.text(WIDTH / 2, y, text, 30, display=True, bold=True)

    def ask(self, title, text, on_yes, on_no=None, yes="Да", no="Нет"):
        """Диалог-вопрос с двумя кнопками. Не блокирует программу."""
        if self.dialog is not None:
            return None
        buttons = [(no, "ghost", on_no), (yes, "primary", on_yes)]
        self.dialog = ui.Dialog(self.screen, "ask", title, text, buttons, self._dialog_closed)
        return self.dialog

    def notify(self, title, text, on_close=None):
        """Предупреждение с одной кнопкой «Понятно»."""
        if self.dialog is not None:
            return None
        buttons = [("Понятно", "primary", on_close)]
        self.dialog = ui.Dialog(self.screen, "warning", title, text, buttons, self._dialog_closed)
        return self.dialog

    def _dialog_closed(self):
        self.dialog = None

    def _on_return(self, event):
        if self.dialog is not None:
            self.dialog.confirm()
        elif self.screen_name == "menu":
            self.menu_play()
        elif self.screen_name == "setup":
            self.setup_start()
        elif self.screen_name == "question":
            self.next_question()
        elif self.screen_name == "result":
            self._play_again()

    def _on_escape(self, event):
        if self.dialog is not None:
            self.dialog.cancel()

    def _on_digit(self, index):
        if self.dialog is None and self.screen_name == "question":
            self.answer(index)

    def exit_app(self):
        if self.dialog is not None:
            return
        self.pause_timer()
        self.ask("Выход", "Закрыть игру?", self.root.destroy, on_no=self._resume_timer,
                 yes="Закрыть", no="Отмена")

    # ------------------------------------------------------------ главное меню
    def show_menu(self):
        s = self._new_screen("menu")
        doodle = ui.blend(ui.BOARD, ui.CHALK, 0.13)
        for text, x, y, angle in DOODLES:
            s.text(x, y, text, 20, doodle, display=True, angle=angle)
        icons.draw_nodes(s, 110, 196, 56, doodle)
        icons.draw_flowchart(s, 694, 196, 56, doodle)
        icons.draw_cylinder(s, 112, 400, 44, doodle)
        icons.draw_target(s, 694, 400, 46, doodle)

        s.text(WIDTH / 2, 112, "ИнфоКвиз", 58, display=True, bold=True)
        icons.draw_squiggle(s, 262, 538, 162, ui.YELLOW, width=4)
        ui.SoundToggle(s, 762, 38, self.sound)
        s.text(WIDTH / 2, 200, "Викторина по информатике", 15, ui.MUTED)

        s.text(242, 240, "Ваше имя", 12, ui.MUTED, bold=True, anchor="w")
        self.name_field = ui.TextField(s, (240, 252, 560, 300), self.name_var)
        self.name_entry = self.name_field.entry
        self.name_entry.focus_set()

        ui.Button(s, (240, 326, 560, 374), "Играть", self.menu_play, "primary", icons.draw_play, 16)
        ui.Button(s, (240, 386, 560, 428), "Таблица рекордов", self.show_records, icon=icons.draw_trophy)
        ui.Button(s, (240, 440, 560, 482), "Правила", self.show_rules, icon=icons.draw_book)
        ui.Button(s, (240, 494, 560, 536), "Выход", self.exit_app, "danger", icons.draw_exit)

    def menu_play(self):
        if not self.name_var.get().strip():
            if self.screen_name == "menu":
                self.name_field.set_error(True)
            self.notify("Имя игрока", "Введите имя, чтобы начать игру.", self._focus_name)
            return
        self.show_setup()

    def splash_done(self):
        """После заставки вернуть фокус полю имени."""
        self._focus_name()

    def _focus_name(self):
        if self.screen_name == "menu":
            self.name_entry.focus_set()

    # ------------------------------------------------------------ правила
    def show_rules(self):
        s = self._new_screen("rules")
        self._title("Правила")
        s.text(WIDTH / 2, 102, RULES_INTRO, 14, ui.CHALK)
        ui.round_rect(s, 40, 128, 760, 520, 22, fill=ui.PANEL, outline=ui.MUTED,
                      width=2, dash=(10, 7))
        for i, (draw, text) in enumerate(RULES):
            y = 168 + i * 52
            s.create_oval(66, y - 18, 102, y + 18, fill=ui.blend(ui.PANEL, ui.YELLOW, 0.12),
                          outline="")
            draw(s, 84, y, 20, ui.YELLOW)
            s.text(120, y, text, 13, ui.CHALK, anchor="w", width=620)
        ui.Button(s, (320, 538, 480, 580), "Назад", self.show_menu, icon=icons.draw_home)

    # ------------------------------------------------------------ настройки игры
    def show_setup(self):
        s = self._new_screen("setup")
        self._title("Настройки игры")

        s.text(34, 108, "Категория", 14, ui.MUTED, bold=True, anchor="w")
        self.category_cards = {}
        width = (WIDTH - 64 - 4 * 9) / 5
        for i, name in enumerate([ALL_CATEGORIES] + CATEGORY_NAMES):
            x = 32 + i * (width + 9)
            card = ui.SelectCard(s, (x, 130, x + width, 282), name, CATEGORY_ICONS[name],
                                 lambda n=name: self.category_var.set(n))
            self.category_cards[name] = card

        s.text(34, 322, "Сложность", 14, ui.MUTED, bold=True, anchor="w")
        self.difficulty_cards = {}
        width = (WIDTH - 64 - 2 * 12) / 3
        for i, (name, seconds) in enumerate(DIFFICULTIES.items()):
            x = 32 + i * (width + 12)
            card = ui.SelectCard(s, (x, 340, x + width, 408), name, icons.draw_clock,
                                 lambda n=name: self.difficulty_var.set(n),
                                 subtitle=f"{seconds} с на вопрос", vertical=False)
            self.difficulty_cards[name] = card
        self._sync_setup()

        s.text(WIDTH / 2, 452, f"В игре {QUESTIONS_PER_GAME} случайных вопросов и {START_LIVES} жизни.",
               13, ui.MUTED)
        ui.Button(s, (224, 498, 384, 546), "Назад", self.show_menu, icon=icons.draw_home)
        ui.Button(s, (400, 498, 576, 546), "Начать", self.setup_start, "primary", icons.draw_play, 16)

    def _sync_setup(self):
        """Подсветить выбранные карточки (после щелчка или установки переменной)."""
        if self.screen_name != "setup":
            return
        for name, card in self.category_cards.items():
            card.set_selected(name == self.category_var.get())
        for name, card in self.difficulty_cards.items():
            card.set_selected(name == self.difficulty_var.get())

    def setup_start(self):
        name = self.name_var.get().strip()
        if not name:
            self.show_menu()
            self.name_field.set_error(True)
            self.notify("Имя игрока", "Введите имя в главном меню.", self._focus_name)
            return
        self.start_game(name, self.category_var.get(), self.difficulty_var.get())

    # ------------------------------------------------------------ игра
    def start_game(self, name, category, difficulty, seed=None):
        """Начать новую игру (seed делает порядок вопросов повторяемым)."""
        self.game = Game(name.strip()[:16], category, difficulty, seed)
        self.last_is_record = False
        self._show_question()

    def _show_question(self):
        g = self.game
        q = g.current
        s = self._new_screen("question")

        # Номер вопроса и меловые чёрточки прогресса
        s.text(36, 46, f"Вопрос {g.index + 1} из {g.total}", 22, display=True, bold=True, anchor="w")
        for i in range(g.total):
            x = 38 + i * 24
            color = ui.CHALK if i < g.index else ui.YELLOW if i == g.index else ui.LINE
            s.create_line(x, 84, x + 16, 84, fill=color, width=4, capstyle="round")

        # Кольцо таймера справа сверху
        self.ring = ui.TimerRing(s, 740, 62, 36)

        # Категория и уровень над вопросом
        CATEGORY_ICONS[q["category"]](s, 45, 128, 18, ui.MUTED)
        label = s.text(62, 128, q["category"], 12, ui.MUTED, bold=True, anchor="w", fit=220)
        x = s.bbox(label)[2] + 26
        icons.draw_clock(s, x, 128, 16, ui.MUTED)
        s.text(x + 14, 128, f"{g.difficulty} уровень", 12, ui.MUTED, bold=True, anchor="w")

        # Текст вопроса (длинный - мельче)
        self.question_id = s.text(36, 148, q["question"], 18, bold=True, anchor="nw", width=728)
        for size in (17, 16, 15, 14):
            top, bottom = s.bbox(self.question_id)[1::2]
            if bottom - top <= 82:
                break
            s.itemconfigure(self.question_id, font=ui.body_font(size, True))

        # Четыре плитки ответов 2 x 2
        self.answer_buttons = []
        for i, option in enumerate(q["options"]):
            x1 = 36 + (i % 2) * 372
            y1 = 240 + (i // 2) * 92
            tile = ui.AnswerTile(s, (x1, y1, x1 + 356, y1 + 80), "ABCD"[i], option,
                                 lambda i=i: self.answer(i))
            self.answer_buttons.append(tile)

        # Место для меловой заметки с пояснением
        self.note_box = (36, 426, 764, 536)
        self.message_text = ""
        s.text(WIDTH / 2, 481, "Выберите ответ: щелчок по плитке или клавиши 1-4", 13, ui.FAINT,
               tags=("note",))

        # Нижняя панель: подсказки и выход слева, «Далее» справа
        self.fifty_btn = ui.HintChip(s, (36, 548, 156, 588), "50/50", self.use_fifty, icons.draw_fifty)
        self.skip_btn = ui.HintChip(s, (168, 548, 330, 588), "Пропустить", self.skip_question,
                                    icons.draw_skip)
        ui.Button(s, (342, 548, 474, 588), "В меню", self.leave_game, icon=icons.draw_home)
        ui.SoundToggle(s, 508, 568, self.sound)
        self.next_btn = ui.Button(s, (614, 548, 764, 588), "Далее", self.next_question, "primary",
                                  size=16)
        self.next_btn.set_visible(False)

        if g.fifty_used:
            self.fifty_btn.mark_used()
        if g.skip_used:
            self.skip_btn.mark_used()
        self._update_status()
        self._start_timer()

    def _update_status(self):
        """Счёт, серия (пламя) и жизни (сердца) слева от кольца таймера."""
        g = self.game
        s = self.screen
        s.delete("status")
        tags = ("status",)
        score = s.text(686, 46, str(g.score), 24, ui.YELLOW, display=True, bold=True,
                       anchor="e", tags=tags)
        x = s.bbox(score)[0] - 8
        caption = s.text(x, 48, "Счёт", 12, ui.MUTED, bold=True, anchor="e", tags=tags)
        x = s.bbox(caption)[0] - 30
        streak = s.text(x, 46, str(g.streak), 20, ui.CHALK, display=True, bold=True,
                        anchor="e", tags=tags)
        x = s.bbox(streak)[0] - 14
        active = g.streak > 0
        icons.draw_flame(s, x, 45, 24, ui.CORAL if active else ui.LINE, tags=tags,
                         inner=ui.YELLOW if active else None)
        x -= 44
        for i in range(START_LIVES - 1, -1, -1):
            alive = i < g.lives
            icons.draw_heart(s, x, 46, 24, ui.CORAL if alive else ui.MUTED, tags=tags, filled=alive)
            x -= 30

    # ------------------------------------------------------------ таймер
    def _start_timer(self):
        self.time_left = float(self.game.time_limit)
        self._draw_timer()
        self.timer_id = self.root.after(TICK_MS, self._tick)

    def _tick(self):
        self.timer_id = None
        before = math.ceil(self.time_left)
        self.time_left = max(0.0, self.time_left - TICK_MS / 1000)
        self._draw_timer()
        if 0 < math.ceil(self.time_left) < before <= 6:
            self.sound.play("tick")       # тихий тик на последних 5 секундах
        if self.time_left <= 0:
            self.answer(None)  # время вышло
        else:
            self.timer_id = self.root.after(TICK_MS, self._tick)

    def _draw_timer(self):
        """Плавно «стереть» часть кольца и обновить число секунд."""
        self.ring.set(self.time_left, self.game.time_limit)

    def pause_timer(self):
        """Остановить обратный отсчёт (отменяет отложенный вызов after)."""
        if self.timer_id is not None:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

    def _resume_timer(self):
        """Продолжить отсчёт после закрытия диалога, если вопрос ещё открыт."""
        if self.screen_name == "question" and self._question_active() and self.timer_id is None:
            self.timer_id = self.root.after(TICK_MS, self._tick)

    def force_timeout(self):
        """Имитировать истечение времени (для тестов и скриншотов)."""
        self.pause_timer()
        self.time_left = 0.0
        self._draw_timer()
        self.answer(None)

    # ------------------------------------------------------------ ответы
    def _question_active(self):
        return self.game is not None and not self.game.answered and not self.game.is_over

    def answer(self, index):
        """Обработать ответ: номер варианта 0..3 или None, если время вышло."""
        if not self._question_active():
            return
        if index is not None and index in self.game.hidden:
            return
        self.pause_timer()
        g = self.game
        correct = g.current["answer"]
        result = g.answer(index, int(self.time_left))

        # Плитки: верная - зелёная, выбранная неверная - коралловая, остальные гаснут
        self.answer_buttons[correct].set_status("correct")
        if not result["correct"] and index is not None:
            self.answer_buttons[index].set_status("wrong")
        for tile in self.answer_buttons:
            if tile.status == "normal":
                tile.set_status("locked")
        self.fifty_btn.set_enabled(False)
        self.skip_btn.set_enabled(False)

        if result["correct"]:
            self.sound.play("correct")
        else:
            self.sound.play("timeup" if result["timeout"] else "wrong")

        # Итог и пояснение
        if result["correct"]:
            head = f"Верно! +{result['points']} очков"
            if result["streak_bonus"]:
                head += f" и бонус за серию +{result['streak_bonus']}"
            detail, color = "", ui.GREEN
        else:
            head = "Время вышло!" if result["timeout"] else "Неверно!"
            detail, color = f"Правильный ответ: {g.current['options'][correct]}", ui.CORAL
        self.message_text = (head + " " + detail).strip() + "\n" + g.current["explanation"]
        self._draw_note(head, detail, color, g.current["explanation"])

        self._update_status()
        self.next_btn.set_visible(True)

    def _draw_note(self, head, detail, color, explanation):
        """Меловая заметка: итог ответа и пояснение в пунктирной рамке.

        Строки ставятся одна под другой по их реальным размерам (bbox);
        если пояснение не помещается, его шрифт уменьшается.
        """
        s = self.screen
        s.delete("note")
        x1, y1, x2, y2 = self.note_box
        tags = ("note",)
        ui.round_rect(s, x1, y1, x2, y2, 18, fill=ui.PANEL, outline=ui.MUTED, width=2,
                      dash=(10, 7), tags=tags)
        left, right = x1 + 22, x2 - 22
        head_id = s.text(left, y1 + 10, head, 16, color, display=True, bold=True,
                         anchor="nw", tags=tags)
        bottom = s.bbox(head_id)[3]
        if detail:
            x = s.bbox(head_id)[2] + 12
            detail_id = s.text(x, y1 + 15, detail, 13, ui.CHALK, bold=True, anchor="nw",
                               width=right - x, tags=tags)
            bottom = max(bottom, s.bbox(detail_id)[3])
        self.explanation_id = s.text(left, bottom + 1, explanation, 13, ui.MUTED, anchor="nw",
                                     width=right - left, tags=tags)
        for size in (12, 11, 10):
            if s.bbox(self.explanation_id)[3] <= y2 - 6:
                break
            s.itemconfigure(self.explanation_id, font=ui.body_font(size))

    def answer_correct(self):
        """Дать правильный ответ (для тестов и скриншотов)."""
        if self._question_active():
            self.answer(self.game.current["answer"])

    def answer_wrong(self):
        """Дать неправильный ответ (для тестов и скриншотов)."""
        if self._question_active():
            for i in range(4):
                if i != self.game.current["answer"] and i not in self.game.hidden:
                    self.answer(i)
                    return

    def use_fifty(self):
        if not self._question_active():
            return
        hidden = self.game.use_fifty()
        if hidden:
            self.sound.play("fifty")
        for i in hidden:
            self.answer_buttons[i].set_status("hidden")
        if self.game.fifty_used and not self.fifty_btn.used:
            self.fifty_btn.mark_used()

    def skip_question(self):
        if self._question_active() and self.game.skip():
            self.sound.play("skip")
            self._go_next()

    def next_question(self):
        if self.game is not None and self.game.answered:
            self._go_next()

    def _go_next(self):
        self.game.advance()
        if self.game.is_over:
            self._show_result()
        else:
            self._show_question()

    def leave_game(self):
        """Выйти в меню прямо во время игры (с подтверждением)."""
        self.pause_timer()
        self.ask("Выход в меню", "Прервать игру? Результат не сохранится.", self.show_menu,
                 on_no=self._resume_timer, yes="Выйти", no="Остаться")

    # ------------------------------------------------------------ итоги
    def _show_result(self):
        g = self.game
        self.last_is_record = self.records.add(g.player, g.score, g.category, g.difficulty)
        s = self._new_screen("result")
        self.sound.play("victory" if g.is_win else "gameover")
        if self.last_is_record and self.sound.enabled:
            self.root.after(1000, lambda: self.sound.play("record"))

        if g.is_win:
            icons.draw_trophy(s, WIDTH / 2, 80, 80, ui.YELLOW)
            s.text(WIDTH / 2, 164, "Победа!", 38, ui.GREEN, display=True, bold=True)
        else:
            icons.draw_broken_heart(s, WIDTH / 2, 80, 80, ui.CORAL, ui.BOARD)
            s.text(WIDTH / 2, 164, "Игра окончена", 38, ui.CORAL, display=True, bold=True)
        s.text(WIDTH / 2, 220, f"Игрок: {g.player}", 14, ui.MUTED, fit=480)

        # Панель итогов: счёт слева, три строки статистики справа
        ui.round_rect(s, 120, 244, 680, 404, 20, fill=ui.PANEL, outline=ui.LINE, width=2)
        s.text(215, 284, "Счёт", 14, ui.MUTED, bold=True)
        s.text(215, 338, str(g.score), 46, ui.YELLOW, display=True, bold=True)
        s.create_line(310, 266, 310, 382, fill=ui.LINE, width=2)
        rows = [(icons.draw_check, "Правильных ответов", f"{g.correct_count}/{g.total}"),
                (icons.draw_target, "Точность", f"{g.accuracy}%"),
                (icons.draw_flame, "Лучшая серия", str(g.best_streak))]
        for i, (draw, label, value) in enumerate(rows):
            y = 280 + i * 44
            draw(s, 344, y, 20, ui.MUTED)
            s.text(368, y, label, 14, ui.CHALK, anchor="w")
            s.text(654, y, value, 18, ui.CHALK, display=True, bold=True, anchor="e")

        if self.last_is_record:
            # Значок-звезда и надпись центрируются вместе внутри жёлтой плашки
            font = ui.display_font(17, True)
            group = 22 + 10 + ui.text_width("Новый рекорд!", font)
            left = WIDTH / 2 - group / 2
            ui.round_rect(s, left - 22, 424, left + group + 22, 466, 21, fill=ui.YELLOW, outline=ui.YELLOW)
            icons.draw_star(s, left + 11, 445, 22, ui.INK)
            s.create_text(left + 32, 445, text="Новый рекорд!", font=font, fill=ui.INK, anchor="w")
        else:
            s.text(WIDTH / 2, 445, "Рекорд не побит", 14, ui.MUTED)

        ui.Button(s, (216, 496, 380, 544), "В меню", self.show_menu, icon=icons.draw_home)
        ui.Button(s, (396, 496, 584, 544), "Играть снова", self._play_again, "primary",
                  icons.draw_play, 16)

    def _play_again(self):
        g = self.game
        self.start_game(g.player, g.category, g.difficulty)

    # ------------------------------------------------------------ рекорды
    def show_records(self):
        s = self._new_screen("records")
        self._title("Таблица рекордов")
        ui.round_rect(s, 40, 92, 760, 516, 22, fill=ui.PANEL, outline=ui.LINE, width=2)

        records = self.records.records
        if records:
            columns = [("№", 72, "center"), ("Имя", 102, "w"), ("Очки", 316, "e"),
                       ("Категория", 340, "w"), ("Сложность", 514, "w"), ("Дата", 626, "w")]
            for title, x, anchor in columns:
                s.text(x, 118, title, 12, ui.MUTED, bold=True, anchor=anchor)
            s.create_line(60, 136, 740, 136, fill=ui.LINE, width=2)
            medals = [ui.YELLOW, "#C9D3CF", "#D9A27A"]   # золото, серебро, бронза
            for i, rec in enumerate(records):
                y = 158 + i * 36
                if i < 3:
                    s.create_oval(58, y - 14, 86, y + 14, fill=medals[i], outline="")
                    s.text(72, y, str(i + 1), 13, ui.INK, display=True, bold=True)
                else:
                    s.text(72, y, str(i + 1), 13, ui.MUTED, display=True)
                s.text(102, y, rec["name"], 14, ui.CHALK, bold=i < 3, anchor="w", fit=160)
                s.text(316, y, str(rec["score"]), 16, ui.YELLOW, display=True, bold=True, anchor="e")
                s.text(340, y, rec["category"], 13, ui.CHALK, anchor="w", fit=164)
                s.text(514, y, rec["difficulty"], 13, ui.CHALK, anchor="w", fit=100)
                s.text(626, y, rec["date"], 12, ui.MUTED, anchor="w", fit=120)
        else:
            icons.draw_trophy(s, WIDTH / 2, 260, 90, ui.LINE)
            s.text(WIDTH / 2, 350, "Пока нет записей. Сыграйте первую игру!", 16, ui.MUTED)

        clear = ui.Button(s, (196, 538, 436, 580), "Очистить рекорды", self.clear_records,
                          "danger", icons.draw_trash)
        clear.set_enabled(bool(records))
        ui.Button(s, (452, 538, 604, 580), "Назад", self.show_menu, icon=icons.draw_home)

    def clear_records(self):
        self.ask("Очистка", "Удалить все рекорды? Это действие нельзя отменить.",
                 self._clear_confirmed, yes="Удалить", no="Отмена")

    def _clear_confirmed(self):
        self.records.clear()
        self.show_records()


if __name__ == "__main__":
    root = tk.Tk()
    app = InfoQuizApp(root)
    # Заставка закрывает меню на 2-2.5 с; щелчок или любая клавиша её пропускают
    show_splash(root, app.splash_done, app.sound)
    root.mainloop()
