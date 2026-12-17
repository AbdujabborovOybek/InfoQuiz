"""Заставка ИнфоКвиза: название «пишется» мелом по буквам.

Кадры идут примерно 60 раз в секунду (root.after каждые 16 мс):
1) буквы «ИнфоКвиз» появляются по одной, каждую «проводит» мел слева
   направо (её закрывает прямоугольник цвета доски, который уезжает),
   с небольшим случайным наклоном и сдвигом и пылью мела;
2) под названием рисуется волнистая черта;
3) рядом «выскакивает» жёлтый знак вопроса, проявляется подзаголовок;
4) надпись плавно поднимается точно на место заголовка меню.
Через ~2.3 с заставка убирается, под ней уже готово главное меню.
Щелчок мышью или любая клавиша пропускают заставку.
"""

import random
import tkinter as tk

import icons
import widgets as ui

FRAME_MS = 16                      # ~60 кадров в секунду
TITLE = "ИнфоКвиз"
LETTER_FRAMES = 7                  # кадров на одну букву
START = 6                          # пауза перед первой буквой
SQUIGGLE_START = START + LETTER_FRAMES * len(TITLE)     # 62
SQUIGGLE_FRAMES = 24
QUESTION_START = SQUIGGLE_START + SQUIGGLE_FRAMES        # 86
QUESTION_SIZES = [10, 20, 32, 44, 52, 48, 44, 42, 40]   # «выскакивание» знака
SLIDE_START = 104                  # надпись уезжает вверх, на место заголовка меню
TOTAL_FRAMES = 126                 # ~2.1-2.5 с
OFFSET = 170                       # насколько ниже меню надпись пишется в начале


def _text(canvas, *args, **kw):
    """create_text с наклоном; старый Tk 8.5 наклон не умеет, тогда рисуем ровно."""
    try:
        return canvas.create_text(*args, **kw)
    except tk.TclError:
        kw.pop("angle", None)
        return canvas.create_text(*args, **kw)


class Splash:
    """Заставка поверх окна. step() рисует следующий кадр."""

    def __init__(self, root, on_done, sound=None, seed=None, width=800, height=600):
        self.root = root
        self.on_done = on_done
        self.sound = sound
        self.rnd = random.Random(seed)
        self.frame = 0
        self.after_id = None
        self.finished = False
        ui.setup_fonts(root)

        # Чистая доска без пятен: на ней «шторки» букв незаметны
        self.canvas = tk.Canvas(root, width=width, height=height, bg=ui.BOARD,
                                highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.canvas.focus_set()
        # "break" не пускает нажатие дальше - к клавишам меню под заставкой
        self.canvas.bind("<Key>", self._skip)
        self.canvas.bind("<Button-1>", self._skip)

        self.cx = width / 2
        self._prepare_letters()
        self.squiggle = icons.squiggle_points(262, 538, 162 + OFFSET)
        self.offset = OFFSET       # текущий сдвиг всей надписи вниз
        self.line = None
        self.question = None
        self.subtitle = self.canvas.create_text(self.cx, 200 + OFFSET, text="Викторина по информатике",
                                                font=ui.body_font(15), fill=ui.BOARD)
        self.dust = []             # [id, возраст] - пылинки мела

    def _prepare_letters(self):
        """Разложить буквы как в заголовке меню; каждая под своей шторкой."""
        c = self.canvas
        font = ui.display_font(58, True)
        widths = [ui.text_width(ch, font) for ch in TITLE]
        x = self.cx - sum(widths) / 2
        self.letters = []
        for ch, w in zip(TITLE, widths):
            dy = self.rnd.uniform(-3, 3)          # мел ведёт рука, а не линейка
            angle = self.rnd.uniform(-4, 4)
            letter = _text(c, x + w / 2, 112 + OFFSET + dy, text=ch, font=font, fill=ui.CHALK,
                                   angle=angle)
            box = c.bbox(letter)
            cover = c.create_rectangle(*box, fill=ui.BOARD, outline="")
            self.letters.append((cover, box))
            x += w
        self.title_right = x

    def start(self):
        self._loop()

    def _loop(self):
        self.after_id = None
        if self.step():
            self.after_id = self.root.after(FRAME_MS, self._loop)
        else:
            self.finish()

    def step(self):
        """Нарисовать очередной кадр. False - анимация закончилась."""
        c = self.canvas
        f = self.frame
        # 1. Буквы: шторка текущей буквы сдвигается вправо
        index = (f - START) // LETTER_FRAMES
        if 0 <= index < len(self.letters):
            cover, (x1, y1, x2, y2) = self.letters[index]
            part = ((f - START) % LETTER_FRAMES + 1) / LETTER_FRAMES
            edge = x1 + (x2 - x1) * part
            c.coords(cover, edge, y1, x2, y2)
            if (f - START) % LETTER_FRAMES == 0 and self.sound is not None:
                self.sound.play("chalk")
            if f % 2 == 0:
                self._add_dust(edge, (y1 + y2) / 2 - 10, y2 - 20)
        # 2. Волнистая черта растёт слева направо
        if SQUIGGLE_START <= f < QUESTION_START:
            pairs = 2 + (len(self.squiggle) // 2 - 2) * (f - SQUIGGLE_START + 1) // SQUIGGLE_FRAMES
            points = self.squiggle[:pairs * 2]
            if self.line is None:
                self.line = c.create_line(*points, fill=ui.YELLOW, width=4, smooth=True,
                                          capstyle="round", joinstyle="round")
            else:
                c.coords(self.line, *points)
        # 3. Знак вопроса «выскакивает», подзаголовок проявляется
        k = f - QUESTION_START
        if 0 <= k < len(QUESTION_SIZES):
            if self.question is None:
                self.question = _text(c, self.title_right + 30, 70 + OFFSET, text="?", fill=ui.YELLOW,
                                              angle=-12)
                if self.sound is not None:
                    self.sound.play("ding")
            c.itemconfigure(self.question, font=ui.display_font(QUESTION_SIZES[k], True))
        if k >= 0:
            c.itemconfigure(self.subtitle, fill=ui.blend(ui.BOARD, ui.MUTED, min(1.0, k / 20)))
        # 4. Плавный подъём (быстро в начале, медленно в конце)
        if f >= SLIDE_START:
            t = (f - SLIDE_START + 1) / (TOTAL_FRAMES - SLIDE_START)
            target = OFFSET * (1 - t) ** 3
            c.move("all", 0, target - self.offset)
            self.offset = target
        self._age_dust()
        self.frame += 1
        return self.frame < TOTAL_FRAMES

    def _add_dust(self, x, top, bottom):
        """Пара пылинок у кончика мела."""
        for _ in range(2):
            px = x + self.rnd.uniform(-6, 10)
            py = self.rnd.uniform(top, bottom)
            r = self.rnd.uniform(0.8, 2.0)
            item = self.canvas.create_oval(px - r, py - r, px + r, py + r, fill=ui.CHALK, outline="")
            self.canvas.tag_lower(item)        # пыль лежит под буквами, а не на них
            self.dust.append([item, 0])

    def _age_dust(self):
        """Пылинки тускнеют и остаются на доске едва заметными."""
        for speck in self.dust:
            speck[1] += 1
            t = min(0.82, speck[1] / 30)
            self.canvas.itemconfigure(speck[0], fill=ui.blend(ui.CHALK, ui.BOARD, t))

    def _skip(self, event=None):
        self.finish()
        return "break"

    def finish(self):
        """Убрать заставку и передать управление меню (один раз)."""
        if self.finished:
            return
        self.finished = True
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
        self.canvas.destroy()
        self.on_done()


def show_splash(root, on_done, sound=None):
    """Показать заставку в окне root; по окончании вызвать on_done()."""
    splash = Splash(root, on_done, sound)
    splash.start()
    return splash
