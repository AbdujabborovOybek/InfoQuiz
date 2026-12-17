"""Цвета, шрифты и нарисованные элементы интерфейса ИнфоКвиза.

Стандартных кнопок, переключателей и окон сообщений в игре нет.
Каждый экран - один холст Screen (tk.Canvas) цвета школьной доски.
Кнопки, плитки ответов, карточки и диалоги рисуются на этом холсте
как группы элементов с общим тегом; события мыши привязаны к тегу.
"""

import math
import random
import tkinter as tk
from tkinter import font as tkfont

import icons

# ---------------------------------------------------------------- палитра
BOARD = "#27453C"     # доска (фон окна)
PANEL = "#1F3832"     # панели и плитки
CHALK = "#F2F0E6"     # мел - основной текст
MUTED = "#A9BDB5"     # приглушённый мел
YELLOW = "#F4D35E"    # жёлтый мел - акцент и счёт
GREEN = "#8BD17C"     # верный ответ
CORAL = "#F08A7E"     # неверный ответ, предупреждения
INK = "#16302A"       # тёмный текст на светлой заливке
DIM = "#0C1814"       # цвет, к которому «тянется» экран под диалогом


def blend(color, other, t):
    """Смешать два цвета #RRGGBB: t=0 - первый цвет, t=1 - второй."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


LINE = blend(BOARD, MUTED, 0.3)      # тонкие меловые линии и рамки
FAINT = blend(BOARD, MUTED, 0.62)    # недоступный текст

# ---------------------------------------------------------------- шрифты
FONTS = {"display": "Arial", "body": "Arial", "bold": "Arial"}


def pick_font(root, families):
    """Вернуть первое установленное семейство шрифтов из списка."""
    installed = set(tkfont.families(root))
    for family in families:
        if family in installed:
            return family
    return families[-1]


def setup_fonts(root):
    """Выбрать шрифты один раз при запуске (сначала macOS, затем Windows)."""
    FONTS["display"] = pick_font(root, ["Chalkboard SE", "Segoe Print", "Comic Sans MS", "Arial"])
    FONTS["body"] = pick_font(root, ["Avenir Next", "Segoe UI", "Arial"])
    FONTS["bold"] = pick_font(root, ["Avenir Next Demi Bold", "Segoe UI Semibold", FONTS["body"]])


def display_font(size, bold=False):
    """Шрифт «мелом» для заголовков, чисел и крупных слов."""
    return (FONTS["display"], size, "bold" if bold else "normal")


def body_font(size, bold=False):
    """Шрифт основного текста; полужирный - отдельным семейством, если оно есть."""
    if not bold:
        return (FONTS["body"], size, "normal")
    if FONTS["bold"] == FONTS["body"]:
        return (FONTS["body"], size, "bold")
    return (FONTS["bold"], size, "normal")


def text_width(text, font):
    """Ширина строки в пикселях для заданного шрифта."""
    return tkfont.Font(family=font[0], size=font[1], weight=font[2]).measure(text)


def fit_font(text, font, max_width, min_size=10):
    """Уменьшать размер шрифта, пока строка не станет уже max_width."""
    family, size, weight = font
    while size > min_size and text_width(text, (family, size, weight)) > max_width:
        size -= 1
    return (family, size, weight)


def fit_line(text, font, max_width):
    """Обрезать строку с многоточием, если она всё равно шире max_width."""
    while len(text) > 1 and text_width(text, font) > max_width:
        text = text[:-2] + "…"
    return text


# ---------------------------------------------------------------- фигуры
def round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """Прямоугольник со скруглёнными углами (сглаженный многоугольник).

    Сглаживание «срезает» угол примерно вдвое, поэтому точки касания
    отнесены от вершины на 1.6 r - видимый радиус получается около r.
    """
    r = min(r * 1.6, (x2 - x1) / 2, (y2 - y1) / 2)
    corners = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    # Точки касания повторяем дважды, чтобы стороны оставались прямыми,
    # а вершины углов (каждая третья точка) - один раз: они и скругляются
    points = []
    for i in range(0, len(corners), 2):
        point = corners[i:i + 2]
        points += point if (i // 2) % 3 == 2 else point * 2
    return canvas.create_polygon(points, smooth=True, **kw)


def recolor(canvas, tag, color):
    """Перекрасить значок: все непустые заливки и контуры элементов тега."""
    for item in canvas.find_withtag(tag):
        options = canvas.itemconfigure(item)
        for name in ("fill", "outline"):
            if name in options and canvas.itemcget(item, name):
                canvas.itemconfigure(item, **{name: color})


# ---------------------------------------------------------------- экран
class Screen(tk.Canvas):
    """Холст-экран цвета доски. Умеет затемняться под диалогом."""

    def __init__(self, master, width, height, sound=None):
        super().__init__(master, width=width, height=height, bg=BOARD,
                         highlightthickness=0, bd=0)
        self.width, self.height = width, height
        self.sound = sound         # SoundPlayer или None
        self.modal = None          # открытый диалог (блокирует остальные элементы)
        self.controls = []         # нарисованные кнопки, плитки и карточки экрана
        self._saved = []           # цвета элементов до затемнения
        self._draw_board()

    def _draw_board(self):
        """Следы стёртого мела: несколько пятен, каждое из трёх вложенных
        овалов чуть светлее доски - края получаются мягкими."""
        rnd = random.Random(7)     # одинаковая доска при каждом запуске
        for _ in range(5):
            x = rnd.randint(-120, self.width - 200)
            y = rnd.randint(-40, self.height - 40)
            w, h = rnd.randint(300, 480), rnd.randint(80, 130)
            for step in range(3):
                pad = step * 18
                self.create_oval(x + pad * 2, y + pad, x + w - pad * 2, y + h - pad,
                                 fill=blend(BOARD, CHALK, 0.012 * (step + 1)), outline="")

    def text(self, x, y, text, size=13, color=CHALK, display=False, bold=False, fit=None, **kw):
        """Надпись шрифтом основного текста или «мелом» (display=True).

        fit - наибольшая ширина однострочной надписи: длинный текст
        сначала набирается мельче, а если не помогло - обрезается.
        """
        font = display_font(size, bold) if display else body_font(size, bold)
        if fit:
            font = fit_font(text, font, fit, min_size=max(9, size - 4))
            text = fit_line(text, font, fit)
        try:
            return self.create_text(x, y, text=text, fill=color, font=font, **kw)
        except tk.TclError:
            # Старый Tk 8.5 не умеет поворачивать текст: рисуем без наклона.
            kw.pop("angle", None)
            return self.create_text(x, y, text=text, fill=color, font=font, **kw)

    def play(self, name):
        """Проиграть звук, если у экрана есть проигрыватель."""
        if self.sound is not None:
            self.sound.play(name)

    def dim(self):
        """Затемнить экран: каждый цвет каждого элемента смешивается с DIM."""
        self._saved = []
        for item in self.find_all():
            if self.type(item) == "window":
                # Встроенное поле ввода всегда рисуется поверх холста,
                # поэтому под диалогом его прячем целиком
                self.itemconfigure(item, state="hidden")
                self._saved.append((item, "state", "normal"))
                continue
            options = self.itemconfigure(item)
            for name in ("fill", "outline"):
                color = self.itemcget(item, name) if name in options else ""
                if color.startswith("#") and len(color) == 7:
                    self._saved.append((item, name, color))
                    self.itemconfigure(item, **{name: blend(color, DIM, 0.65)})
        self.configure(bg=blend(BOARD, DIM, 0.65))

    def undim(self):
        """Вернуть цвета, сохранённые в dim()."""
        for item, name, value in self._saved:
            self.itemconfigure(item, **{name: value})
        self._saved = []
        self.configure(bg=BOARD)


# ---------------------------------------------------------------- элементы
class Control:
    """Основа нарисованного элемента: тег, наведение, нажатие, блокировка.

    Подкласс рисует элементы с тегом self.tag (основа ловит мышь),
    текст и значки дополнительно помечает тегом self.passive (они
    пропускают мышь к основе), а в refresh() перекрашивает всё по состоянию.
    """

    _count = 0
    click_sound = "click"      # звук нажатия (у плиток и подсказок - свои звуки)

    def __init__(self, screen, command=None, tags=()):
        Control._count += 1
        self.tag = "ctl%d" % Control._count
        self.passive = self.tag + "p"
        self.tags = (self.tag,) + tuple(tags)
        self.screen = screen
        self.command = command
        self.enabled = True
        self.hover = False
        self.pressed = False
        self.in_dialog = "dialog" in tags
        screen.controls.append(self)
        screen.tag_bind(self.tag, "<Enter>", self._on_enter)
        screen.tag_bind(self.tag, "<Leave>", self._on_leave)
        screen.tag_bind(self.tag, "<ButtonPress-1>", self._on_press)
        screen.tag_bind(self.tag, "<ButtonRelease-1>", self._on_release)

    def _blocked(self):
        """Элемент закрыт диалогом (сам он не в диалоге)."""
        return self.screen.modal is not None and not self.in_dialog

    def _active(self):
        return self.enabled and not self._blocked()

    def _finish_drawing(self):
        """Текст и значки получают state=disabled и не перехватывают мышь."""
        self.screen.itemconfigure(self.passive, state="disabled")
        self.refresh()

    def state(self):
        if not self.enabled:
            return "disabled"
        if self.pressed:
            return "pressed"
        if self.hover:
            return "hover"
        return "normal"

    def _on_enter(self, event):
        if self._active():
            self.hover = True
            self.screen.configure(cursor="hand2")
            self.refresh()

    def _on_leave(self, event):
        self.hover = self.pressed = False
        self.screen.configure(cursor="")
        if not self._blocked():
            self.refresh()

    def _on_press(self, event):
        if self._active():
            self.pressed = True
            self.refresh()

    def _on_release(self, event):
        was_pressed = self.pressed
        self.pressed = False
        if was_pressed and self._active():
            self.refresh()
            if self.click_sound:
                self.screen.play(self.click_sound)
            if self.command:
                self.command()

    def set_enabled(self, enabled):
        self.enabled = enabled
        if not enabled and self.hover:
            self.hover = False
            self.screen.configure(cursor="")
        self.refresh()

    def refresh(self):
        """Перекрасить элемент по состоянию (переопределяется в подклассах)."""


class Button(Control):
    """Кнопка: скруглённая плашка, необязательный значок и надпись.

    Стили: primary (жёлтый мел), ghost (контур мелом), danger (коралл).
    Состояния: обычное, наведение, нажатие, недоступна.
    """

    STYLES = {
        # стиль: (заливка, контур, текст) в обычном состоянии
        "primary": (YELLOW, YELLOW, INK),
        "ghost": (PANEL, LINE, CHALK),
        "danger": (PANEL, blend(BOARD, CORAL, 0.45), CORAL),
    }

    def __init__(self, screen, box, text, command=None, style="ghost", icon=None,
                 size=14, tags=()):
        super().__init__(screen, command, tags)
        self.style = style
        self.box = box
        self.visible = True
        x1, y1, x2, y2 = box
        self.body = round_rect(screen, x1, y1, x2, y2, min(16, (y2 - y1) / 2),
                               width=2, tags=self.tags)
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        icon_size = round((y2 - y1) * 0.42)
        room = x2 - x1 - 28 - (icon_size + 10 if icon else 0)
        font = fit_font(text, body_font(size, True), room)
        if icon:
            # Значок и надпись центрируются вместе
            group = icon_size + 10 + text_width(text, font)
            ix = cx - group / 2 + icon_size / 2
            icon(screen, ix, cy, icon_size, CHALK, tags=self.tags + (self.passive, self.tag + "i"))
            self.label = screen.create_text(ix + icon_size / 2 + 10, cy, text=text, font=font,
                                            anchor="w", tags=self.tags + (self.passive,))
        else:
            self.label = screen.create_text(cx, cy, text=text, font=font,
                                            tags=self.tags + (self.passive,))
        self._finish_drawing()

    def colors(self):
        """Заливка, контур и цвет текста для текущего состояния."""
        fill, outline, ink = self.STYLES[self.style]
        state = self.state()
        if state == "disabled":
            return PANEL, blend(BOARD, LINE, 0.5), FAINT
        if self.style == "primary":
            if state == "hover":
                return blend(YELLOW, CHALK, 0.45), blend(YELLOW, CHALK, 0.45), ink
            if state == "pressed":
                return blend(YELLOW, INK, 0.2), blend(YELLOW, INK, 0.2), ink
        else:
            if state == "hover":
                return blend(PANEL, CHALK, 0.07), ink, ink
            if state == "pressed":
                return blend(PANEL, DIM, 0.45), ink, ink
        return fill, outline, ink

    def refresh(self):
        if self._blocked():
            return
        fill, outline, ink = self.colors()
        self.screen.itemconfigure(self.body, fill=fill, outline=outline)
        self.screen.itemconfigure(self.label, fill=ink)
        recolor(self.screen, self.tag + "i", ink)

    def set_visible(self, visible):
        """Показать или спрятать кнопку (её место на экране остаётся)."""
        self.visible = visible
        self.screen.itemconfigure(self.tag, state="normal" if visible else "hidden")
        if visible:
            self.screen.itemconfigure(self.passive, state="disabled")
        self.set_enabled(visible)


class HintChip(Button):
    """Подсказка «50/50» или «Пропустить». Использованная - зачёркнута."""

    click_sound = None         # у каждой подсказки свой звук

    def __init__(self, screen, box, text, command, icon):
        super().__init__(screen, box, text, command, "ghost", icon, size=14)
        self.used = False

    def mark_used(self):
        """Зачеркнуть подсказку меловой чертой и отключить её."""
        self.used = True
        x1, y1, x2, y2 = self.box
        self.screen.create_line(x1 + 14, y2 - 12, x2 - 14, y1 + 12, fill=MUTED, width=2,
                                capstyle="round", state="disabled",
                                tags=self.tags + (self.passive,))
        self.set_enabled(False)


class AnswerTile(Control):
    """Плитка варианта ответа: кружок с буквой и текст варианта.

    status: normal - можно выбрать; correct - верный (зелёный, галочка);
    wrong - выбранный неверный (коралл, крестик); locked - ответ уже дан;
    hidden - убран подсказкой 50/50 (пунктирный контур).
    """

    click_sound = None         # звук зависит от того, верен ли ответ

    def __init__(self, screen, box, letter, text, command):
        super().__init__(screen, command)
        self.box = box
        self.status = "normal"
        x1, y1, x2, y2 = box
        cx, cy = x1 + 37, (y1 + y2) / 2
        self.badge_center = (cx, cy)
        self.body = round_rect(screen, x1, y1, x2, y2, 16, width=2, tags=self.tags)
        self.badge = screen.create_oval(cx - 18, cy - 18, cx + 18, cy + 18, width=2,
                                        tags=self.tags + (self.passive,))
        self.letter = screen.create_text(cx, cy - 1, text=letter, font=display_font(15, True),
                                         tags=self.tags + (self.passive,))
        self.text_id = screen.create_text(x1 + 70, cy, text=text, anchor="w", width=x2 - x1 - 86,
                                          font=body_font(14), tags=self.tags + (self.passive,))
        # Длинный вариант: уменьшаем шрифт, пока текст не поместится в плитку
        for size in (13, 12, 11):
            top, bottom = screen.bbox(self.text_id)[1::2]
            if bottom - top <= y2 - y1 - 14:
                break
            screen.itemconfigure(self.text_id, font=body_font(size))
        self._finish_drawing()

    def refresh(self):
        if self._blocked():
            return
        hot = self.status == "normal" and self.state() in ("hover", "pressed")
        if self.status == "correct":
            body, outline, ink, badge, badge_fill = GREEN, GREEN, INK, INK, INK
        elif self.status == "wrong":
            body, outline, ink, badge, badge_fill = CORAL, CORAL, INK, INK, INK
        elif self.status == "locked":
            body, outline, ink, badge, badge_fill = PANEL, blend(BOARD, LINE, 0.6), FAINT, FAINT, ""
        elif self.status == "hidden":
            body, outline, ink, badge, badge_fill = "", LINE, "", "", ""
        elif hot:
            body = blend(PANEL, CHALK, 0.06) if self.state() == "hover" else blend(PANEL, DIM, 0.4)
            outline, ink, badge, badge_fill = YELLOW, CHALK, YELLOW, YELLOW
        else:
            body, outline, ink, badge, badge_fill = PANEL, LINE, CHALK, MUTED, ""
        s = self.screen
        s.itemconfigure(self.body, fill=body, outline=outline,
                        dash=(7, 6) if self.status == "hidden" else ())
        s.itemconfigure(self.text_id, fill=ink)
        s.itemconfigure(self.badge, outline=badge, fill=badge_fill)
        s.itemconfigure(self.letter, fill=INK if hot else ink)

    def set_status(self, status):
        """Показать итог для варианта: correct, wrong, locked или hidden."""
        self.status = status
        self.hover = self.pressed = False
        s = self.screen
        if status in ("correct", "wrong"):
            cx, cy = self.badge_center
            if status == "correct":
                icons.draw_check(s, cx, cy, 22, GREEN, tags=self.tags + (self.passive,))
            else:
                icons.draw_cross(s, cx, cy, 22, CORAL, tags=self.tags + (self.passive,))
        if status == "hidden":
            s.itemconfigure(self.passive, state="hidden")
        else:
            s.itemconfigure(self.passive, state="disabled")
            if status in ("correct", "wrong"):
                s.itemconfigure(self.letter, state="hidden")
        self.set_enabled(False)


class SelectCard(Control):
    """Выбираемая карточка со значком: категория или уровень сложности.

    vertical=True - значок сверху, подпись снизу (категории);
    vertical=False - значок слева, заголовок и подзаголовок справа.
    """

    def __init__(self, screen, box, title, icon, command, subtitle="", vertical=True):
        super().__init__(screen, command)
        self.selected = False
        self.box = box
        x1, y1, x2, y2 = box
        self.body = round_rect(screen, x1, y1, x2, y2, 16, width=2, tags=self.tags)
        icon_tags = self.tags + (self.passive, self.tag + "i")
        self.subtitle = None
        if vertical:
            cx = (x1 + x2) / 2
            icon(screen, cx, y1 + 50, 44, MUTED, tags=icon_tags)
            # Самое длинное слово должно помещаться в строку целиком
            font = body_font(12, True)
            longest = max(title.split(), key=lambda word: text_width(word, font))
            font = fit_font(longest, font, x2 - x1 - 12)
            self.title = screen.create_text(cx, y1 + 112, text=title, font=font,
                                            width=x2 - x1 - 10, justify="center",
                                            tags=self.tags + (self.passive,))
        else:
            cy = (y1 + y2) / 2
            icon(screen, x1 + 36, cy, 28, MUTED, tags=icon_tags)
            room = x2 - x1 - 76
            self.title = screen.create_text(x1 + 64, cy - 10, text=title, anchor="w",
                                            font=fit_font(title, body_font(15, True), room),
                                            tags=self.tags + (self.passive,))
            self.subtitle = screen.create_text(x1 + 64, cy + 13, text=subtitle, anchor="w",
                                               font=fit_font(subtitle, body_font(12), room),
                                               tags=self.tags + (self.passive,))
        self._finish_drawing()

    def set_selected(self, selected):
        self.selected = selected
        self.refresh()

    def refresh(self):
        if self._blocked():
            return
        if self.selected:
            fill, outline, icon_color, width = blend(PANEL, YELLOW, 0.1), YELLOW, YELLOW, 3
        elif self.state() in ("hover", "pressed"):
            fill, outline, icon_color, width = blend(PANEL, CHALK, 0.05), CHALK, CHALK, 2
        else:
            fill, outline, icon_color, width = PANEL, LINE, MUTED, 2
        s = self.screen
        s.itemconfigure(self.body, fill=fill, outline=outline, width=width)
        s.itemconfigure(self.title, fill=CHALK if self.selected else blend(CHALK, MUTED, 0.5))
        if self.subtitle:
            s.itemconfigure(self.subtitle, fill=YELLOW if self.selected else MUTED)
        recolor(s, self.tag + "i", icon_color)


class SoundToggle(Control):
    """Круглая кнопка с динамиком: включает и выключает звук."""

    def __init__(self, screen, cx, cy, player):
        super().__init__(screen, self.toggle)
        self.player = player
        self.cx, self.cy = cx, cy
        self.box = (cx - 20, cy - 20, cx + 20, cy + 20)
        self.body = screen.create_oval(*self.box, width=2, tags=self.tags)
        self._draw_icon()
        self._finish_drawing()

    def _draw_icon(self):
        s = self.screen
        s.delete(self.tag + "i")
        on = not self.player.muted
        icons.draw_speaker(s, self.cx - 1, self.cy, 20, CHALK, on=on,
                           tags=self.tags + (self.passive, self.tag + "i"))
        s.itemconfigure(self.passive, state="disabled")

    def toggle(self):
        self.player.toggle()
        self._draw_icon()
        self.refresh()

    def refresh(self):
        if self._blocked():
            return
        hot = self.state() in ("hover", "pressed")
        color = (YELLOW if hot else MUTED) if not self.player.muted else (CORAL if hot else FAINT)
        self.screen.itemconfigure(self.body, fill=blend(PANEL, CHALK, 0.06) if hot else PANEL,
                                  outline=color if hot else LINE)
        recolor(self.screen, self.tag + "i", color)


class TextField:
    """Поле ввода: нарисованная рамка и голый курсор tk.Entry внутри."""

    def __init__(self, screen, box, variable):
        self.screen = screen
        self.error = False
        x1, y1, x2, y2 = box
        self.frame = round_rect(screen, x1, y1, x2, y2, 14, fill=PANEL, outline=LINE, width=2)
        self.entry = tk.Entry(screen, textvariable=variable, font=body_font(16), justify="center",
                              relief="flat", bd=0, highlightthickness=0, bg=PANEL, fg=CHALK,
                              insertbackground=YELLOW, insertwidth=2,
                              selectbackground=blend(PANEL, YELLOW, 0.35), selectforeground=CHALK)
        screen.create_window((x1 + x2) / 2, (y1 + y2) / 2, window=self.entry,
                             width=x2 - x1 - 32, height=y2 - y1 - 14)
        self.entry.bind("<FocusIn>", lambda e: self._paint())
        self.entry.bind("<FocusOut>", lambda e: self._paint())
        self.entry.bind("<Key>", lambda e: self.set_error(False))

    def _paint(self):
        """Рамка: коралл - ошибка, жёлтая - фокус, иначе тонкая меловая."""
        if self.screen.modal is not None:
            return
        if self.error:
            color = CORAL
        elif self.screen.focus_get() is self.entry:
            color = YELLOW
        else:
            color = LINE
        self.screen.itemconfigure(self.frame, outline=color)

    def set_error(self, error):
        self.error = error
        self._paint()


class TimerRing:
    """Кольцо обратного отсчёта: дуга тает по часовой стрелке и меняет цвет
    мел -> жёлтый -> коралл. Внутри - число оставшихся секунд."""

    def __init__(self, screen, cx, cy, r, width=7):
        self.screen = screen
        self.cx, self.cy, self.r, self.width = cx, cy, r, width
        box = (cx - r, cy - r, cx + r, cy + r)
        screen.create_oval(*box, outline=LINE, width=width)
        self.arc = screen.create_arc(*box, start=90, extent=-359.9, style="arc", width=width)
        d = width / 2
        self.cap_start = screen.create_oval(cx - d, cy - r - d, cx + d, cy - r + d, width=0)
        self.cap_end = screen.create_oval(0, 0, 0, 0, width=0)
        self.digits = screen.create_text(cx, cy - 8, font=display_font(22, True))
        self.caption = screen.create_text(cx, cy + 21, text="сек", font=body_font(10), fill=MUTED)

    @staticmethod
    def color_for(share):
        """Цвет по доле оставшегося времени (плавный переход)."""
        if share > 0.5:
            return blend(YELLOW, CHALK, (share - 0.5) * 2)
        return blend(CORAL, YELLOW, share * 2)

    def set(self, time_left, limit):
        """Перерисовать кольцо для time_left секунд из limit."""
        s = self.screen
        share = max(0.0, min(1.0, time_left / limit))
        color = self.color_for(share)
        s.itemconfigure(self.digits, text=str(math.ceil(time_left)), fill=color)
        visible = "normal" if share > 0 else "hidden"
        for item in (self.arc, self.cap_start, self.cap_end):
            s.itemconfigure(item, state=visible)
        if share <= 0:
            return
        s.itemconfigure(self.arc, extent=-359.9 * share, outline=color)
        # Скруглённые концы дуги - два маленьких круга
        angle = math.radians(90 - 360 * share)
        x = self.cx + self.r * math.cos(angle)
        y = self.cy - self.r * math.sin(angle)
        d = self.width / 2
        s.coords(self.cap_end, x - d, y - d, x + d, y + d)
        s.itemconfigure(self.cap_end, fill=color)
        s.itemconfigure(self.cap_start, fill=color)


class Dialog:
    """Модальный диалог внутри окна: затемнённый экран и карточка.

    Программа не ждёт ответа: результат приходит в функции-обработчики.
    buttons - список (надпись, стиль, функция); первая кнопка - «отмена»,
    последняя - «подтверждение». Esc = cancel(), Enter = confirm().
    """

    WIDTH, HEIGHT = 440, 200

    def __init__(self, screen, kind, title, text, buttons, on_close):
        self.screen = screen
        self.kind = kind               # "ask" - вопрос, "warning" - предупреждение
        self.title = title
        self.text = text
        self.specs = buttons
        self.on_close = on_close
        screen.dim()
        screen.modal = self
        screen.configure(cursor="")
        self._draw()

    def _draw(self):
        s = self.screen
        x1 = (s.width - self.WIDTH) / 2
        y1 = (s.height - self.HEIGHT) / 2 - 10
        x2, y2 = x1 + self.WIDTH, y1 + self.HEIGHT
        accent = YELLOW if self.kind == "ask" else CORAL
        tags = ("dialog",)
        round_rect(s, x1, y1, x2, y2, 20, fill=PANEL, outline=blend(PANEL, accent, 0.6),
                   width=2, tags=tags)
        # Значок в кружке слева
        icx, icy = x1 + 54, y1 + 56
        s.create_oval(icx - 26, icy - 26, icx + 26, icy + 26, fill=blend(PANEL, accent, 0.14),
                      outline=accent, width=2, tags=tags)
        draw = icons.draw_question if self.kind == "ask" else icons.draw_warning
        draw(s, icx, icy, 28, accent, tags=tags)
        s.text(x1 + 100, y1 + 44, self.title, 20, CHALK, display=True, bold=True,
               anchor="w", fit=self.WIDTH - 124, tags=tags)
        s.text(x1 + 100, y1 + 70, self.text, 13, MUTED, anchor="nw",
               width=self.WIDTH - 126, tags=tags)
        # Кнопки справа внизу, последняя - главная
        self.buttons = []
        right = x2 - 24
        for index in range(len(self.specs) - 1, -1, -1):
            label, style, _ = self.specs[index]
            w = max(110, text_width(label, body_font(14, True)) + 44)
            box = (right - w, y2 - 62, right, y2 - 22)
            self.buttons.insert(0, Button(s, box, label, lambda i=index: self.press(i), style,
                                          tags=tags))
            right -= w + 12

    def press(self, index):
        """Нажать кнопку диалога по номеру (слева направо)."""
        callback = self.specs[index][2]
        self.close()
        if callback:
            callback()

    def confirm(self):
        self.press(len(self.specs) - 1)

    def cancel(self):
        self.press(0)

    def close(self):
        """Убрать диалог и вернуть экрану цвета (без вызова обработчиков)."""
        s = self.screen
        s.delete("dialog")
        s.modal = None
        s.undim()
        s.configure(cursor="")
        self.on_close()
