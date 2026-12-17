"""Значки ИнфоКвиза, нарисованные примитивами Canvas.

Каждая функция рисует значок с центром (cx, cy) и размером size
(примерно ширина значка в пикселях) цветом color. Параметр tags
передаётся всем элементам значка, чтобы его можно было перекрасить
или удалить вместе с кнопкой. Никаких картинок и символов-эмодзи.
"""

import math


def _w(size, k=10):
    """Толщина линии, пропорциональная размеру значка."""
    return max(2, round(size / k))


def _line(c, points, color, size, tags, k=10, smooth=False, arrow=None):
    """Линия с круглыми концами - основа большинства значков."""
    options = {"fill": color, "width": _w(size, k), "capstyle": "round",
               "joinstyle": "round", "smooth": smooth, "tags": tags}
    if arrow:
        options["arrow"] = arrow
        options["arrowshape"] = (size * 0.3, size * 0.3, size * 0.14)
    return c.create_line(*points, **options)


def _circle(c, cx, cy, r, tags, fill="", outline="", width=1):
    return c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill,
                         outline=outline, width=width, tags=tags)


# ---------------------------------------------------------------- игра
def draw_play(c, cx, cy, size, color, tags=()):
    """Треугольник «играть» со скруглёнными углами."""
    s = size / 2
    points = [cx - s * 0.5, cy - s * 0.7, cx + s * 0.75, cy, cx - s * 0.5, cy + s * 0.7]
    c.create_polygon(points, fill=color, outline=color, width=_w(size, 6),
                     joinstyle="round", tags=tags)


def _heart_points(cx, cy, size):
    """Точки сердца по известной параметрической кривой."""
    k = size / 34
    points = []
    for step in range(48):
        t = 2 * math.pi * step / 48
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        points += [cx + x * k, cy - (y + 2.5) * k]
    return points


def draw_heart(c, cx, cy, size, color, tags=(), filled=True):
    """Сердце: закрашенное (жизнь есть) или контурное (жизнь потеряна)."""
    points = _heart_points(cx, cy, size)
    if filled:
        c.create_polygon(points, fill=color, outline=color, width=2, joinstyle="round", tags=tags)
    else:
        c.create_polygon(points, fill="", outline=color, width=_w(size, 11),
                         joinstyle="round", tags=tags)


def draw_broken_heart(c, cx, cy, size, color, bg, tags=()):
    """Разбитое сердце: закрашенное сердце и трещина цветом фона."""
    draw_heart(c, cx, cy, size, color, tags)
    s = size / 2
    crack = [cx - s * 0.05, cy - s * 0.62, cx + s * 0.14, cy - s * 0.25,
             cx - s * 0.16, cy + s * 0.05, cx + s * 0.1, cy + s * 0.32, cx, cy + s * 0.58]
    c.create_line(*crack, fill=bg, width=max(3, round(size / 14)),
                  joinstyle="miter", capstyle="round", tags=tags)


def draw_flame(c, cx, cy, size, color, tags=(), inner=None):
    """Пламя серии: внешний язык и (необязательно) внутренний другим цветом.

    Повторённая точка остаётся острым углом сглаженного многоугольника.
    """
    s = size / 2
    outer = [(0.05, -1), (0.05, -1), (0.42, -0.5), (0.74, 0.02), (0.72, 0.52), (0.38, 0.96),
             (0, 1), (-0.38, 0.96), (-0.72, 0.52), (-0.7, 0.05), (-0.5, -0.38), (-0.5, -0.38),
             (-0.3, -0.12), (-0.12, -0.55)]
    points = []
    for x, y in outer:
        points += [cx + x * s, cy + y * s]
    c.create_polygon(points, fill=color, outline=color, width=2, smooth=True, tags=tags)
    if inner:
        drop = [(0.02, -0.15), (0.02, -0.15), (0.32, 0.3), (0.32, 0.72), (0, 0.9),
                (-0.32, 0.72), (-0.32, 0.3)]
        points = []
        for x, y in drop:
            points += [cx + x * s, cy + y * s]
        c.create_polygon(points, fill=inner, outline=inner, smooth=True, tags=tags)


def draw_check(c, cx, cy, size, color, tags=()):
    s = size / 2
    _line(c, [cx - s * 0.7, cy + s * 0.05, cx - s * 0.2, cy + s * 0.55, cx + s * 0.75, cy - s * 0.55],
          color, size, tags, k=6)


def draw_cross(c, cx, cy, size, color, tags=()):
    s = size / 2 * 0.62
    _line(c, [cx - s, cy - s, cx + s, cy + s], color, size, tags, k=6)
    _line(c, [cx - s, cy + s, cx + s, cy - s], color, size, tags, k=6)


def draw_clock(c, cx, cy, size, color, tags=()):
    s = size / 2
    _circle(c, cx, cy, s * 0.88, tags, outline=color, width=_w(size, 9))
    _line(c, [cx, cy - s * 0.5, cx, cy, cx + s * 0.38, cy + s * 0.22], color, size, tags, k=9)


def draw_skip(c, cx, cy, size, color, tags=()):
    """«Пропустить»: треугольник «вперёд» и черта (как «следующий трек»)."""
    s = size / 2
    c.create_polygon(cx - s * 0.75, cy - s * 0.65, cx + s * 0.35, cy, cx - s * 0.75, cy + s * 0.65,
                     fill=color, outline=color, width=_w(size, 9), joinstyle="round", tags=tags)
    _line(c, [cx + s * 0.75, cy - s * 0.65, cx + s * 0.75, cy + s * 0.65], color, size, tags, k=6)


def draw_fifty(c, cx, cy, size, color, tags=()):
    """«50/50»: круг, левая половина закрашена."""
    r = size / 2 * 0.85
    c.create_arc(cx - r, cy - r, cx + r, cy + r, start=90, extent=180, style="pieslice",
                 fill=color, outline=color, tags=tags)
    _circle(c, cx, cy, r, tags, outline=color, width=_w(size, 9))


def draw_home(c, cx, cy, size, color, tags=()):
    s = size / 2
    _line(c, [cx - s * 0.85, cy - s * 0.05, cx, cy - s * 0.8, cx + s * 0.85, cy - s * 0.05],
          color, size, tags, k=9)
    _line(c, [cx - s * 0.55, cy - s * 0.25, cx - s * 0.55, cy + s * 0.75, cx + s * 0.55, cy + s * 0.75,
              cx + s * 0.55, cy - s * 0.25], color, size, tags, k=9)


def draw_trash(c, cx, cy, size, color, tags=()):
    s = size / 2
    _line(c, [cx - s * 0.8, cy - s * 0.55, cx + s * 0.8, cy - s * 0.55], color, size, tags, k=9)
    _line(c, [cx - s * 0.25, cy - s * 0.55, cx - s * 0.25, cy - s * 0.8, cx + s * 0.25, cy - s * 0.8,
              cx + s * 0.25, cy - s * 0.55], color, size, tags, k=11)
    _line(c, [cx - s * 0.6, cy - s * 0.35, cx - s * 0.48, cy + s * 0.8, cx + s * 0.48, cy + s * 0.8,
              cx + s * 0.6, cy - s * 0.35], color, size, tags, k=9)
    _line(c, [cx, cy - s * 0.15, cx, cy + s * 0.5], color, size, tags, k=12)


def draw_star(c, cx, cy, size, color, tags=()):
    """Пятиконечная звезда со скруглёнными концами."""
    outer, inner = size / 2, size / 2 * 0.45
    points = []
    for i in range(10):
        r = outer if i % 2 == 0 else inner
        a = math.pi / 2 + i * math.pi / 5
        points += [cx + r * math.cos(a), cy - r * math.sin(a)]
    c.create_polygon(points, fill=color, outline=color, width=_w(size, 12),
                     joinstyle="round", tags=tags)


def draw_trophy(c, cx, cy, size, color, tags=()):
    """Кубок: чаша, ручки-дуги, ножка и подставка."""
    s = size / 2
    w = _w(size, 9)
    cup = [cx - s * 0.6, cy - s * 0.85, cx - s * 0.6, cy - s * 0.85, cx + s * 0.6, cy - s * 0.85,
           cx + s * 0.6, cy - s * 0.85, cx + s * 0.56, cy - s * 0.2, cx, cy + s * 0.3,
           cx - s * 0.56, cy - s * 0.2]
    c.create_polygon(cup, fill=color, outline=color, smooth=True, width=2, tags=tags)
    for side in (-1, 1):
        x = cx + side * s * 0.62
        c.create_arc(x - s * 0.32, cy - s * 0.72, x + s * 0.32, cy - s * 0.08,
                     start=90 if side < 0 else -90, extent=180, style="arc",
                     outline=color, width=w, tags=tags)
    _line(c, [cx, cy + s * 0.2, cx, cy + s * 0.62], color, size, tags, k=6)
    round_base = [cx - s * 0.45, cy + s * 0.68, cx + s * 0.45, cy + s * 0.68,
                  cx + s * 0.5, cy + s * 0.9, cx - s * 0.5, cy + s * 0.9]
    c.create_polygon(round_base, fill=color, outline=color, width=2, joinstyle="round", tags=tags)


def draw_book(c, cx, cy, size, color, tags=()):
    """Раскрытая книга (правила)."""
    s = size / 2
    for side in (-1, 1):
        _line(c, [cx, cy - s * 0.5, cx + side * s * 0.4, cy - s * 0.72, cx + side * s * 0.9, cy - s * 0.62,
                  cx + side * s * 0.9, cy + s * 0.62, cx + side * s * 0.4, cy + s * 0.52, cx, cy + s * 0.72],
              color, size, tags, k=10)
    _line(c, [cx, cy - s * 0.5, cx, cy + s * 0.72], color, size, tags, k=10)


def draw_exit(c, cx, cy, size, color, tags=()):
    """Дверь и стрелка наружу."""
    s = size / 2
    _line(c, [cx + s * 0.1, cy - s * 0.85, cx - s * 0.75, cy - s * 0.85, cx - s * 0.75, cy + s * 0.85,
              cx + s * 0.1, cy + s * 0.85], color, size, tags, k=9)
    _line(c, [cx - s * 0.25, cy, cx + s * 0.9, cy], color, size, tags, k=9, arrow="last")


def draw_flag(c, cx, cy, size, color, tags=()):
    s = size / 2
    _line(c, [cx - s * 0.6, cy + s * 0.9, cx - s * 0.6, cy - s * 0.85], color, size, tags, k=9)
    c.create_polygon(cx - s * 0.6, cy - s * 0.85, cx + s * 0.8, cy - s * 0.55, cx - s * 0.6, cy - s * 0.1,
                     fill=color, outline=color, joinstyle="round", width=2, tags=tags)


def draw_target(c, cx, cy, size, color, tags=()):
    s = size / 2
    _circle(c, cx, cy, s * 0.88, tags, outline=color, width=_w(size, 10))
    _circle(c, cx, cy, s * 0.5, tags, outline=color, width=_w(size, 10))
    _circle(c, cx, cy, s * 0.15, tags, fill=color, outline=color)


def draw_plus(c, cx, cy, size, color, tags=()):
    s = size / 2 * 0.75
    _line(c, [cx - s, cy, cx + s, cy], color, size, tags, k=6)
    _line(c, [cx, cy - s, cx, cy + s], color, size, tags, k=6)


def draw_question(c, cx, cy, size, color, tags=()):
    """Знак вопроса из дуги, отрезка и точки (для диалога-вопроса)."""
    s = size / 2
    r = s * 0.42
    c.create_arc(cx - r, cy - s * 0.75, cx + r, cy - s * 0.75 + 2 * r, start=160, extent=-250,
                 style="arc", outline=color, width=_w(size, 7), tags=tags)
    _line(c, [cx + r * 0.3, cy - s * 0.02, cx, cy + s * 0.15, cx, cy + s * 0.3], color, size, tags, k=7)
    _circle(c, cx, cy + s * 0.72, _w(size, 7) * 0.75, tags, fill=color, outline=color)


def draw_warning(c, cx, cy, size, color, tags=()):
    """Восклицательный знак (для предупреждения)."""
    s = size / 2
    _line(c, [cx, cy - s * 0.75, cx, cy + s * 0.25], color, size, tags, k=6)
    _circle(c, cx, cy + s * 0.68, _w(size, 6) * 0.7, tags, fill=color, outline=color)


# ---------------------------------------------------------------- категории
def draw_stack(c, cx, cy, size, color, tags=()):
    """«Все категории»: стопка из трёх листов."""
    s = size / 2
    for i, dy in enumerate((0.5, 0.0, -0.5)):
        y = cy + dy * s
        points = [cx - s * 0.9, y, cx, y - s * 0.38, cx + s * 0.9, y, cx, y + s * 0.38]
        if i == 2:
            c.create_polygon(points, fill=color, outline=color, width=_w(size, 14),
                             joinstyle="round", tags=tags)
        else:
            _line(c, points[:2] + points[6:8] + points[4:6], color, size, tags, k=14)


def draw_flowchart(c, cx, cy, size, color, tags=()):
    """«Алгоритмы»: блок-схема - прямоугольник, ромб, прямоугольник."""
    s = size / 2
    w = _w(size, 16)
    c.create_rectangle(cx - s * 0.38, cy - s * 0.95, cx + s * 0.38, cy - s * 0.6,
                       outline=color, width=w, tags=tags)
    c.create_polygon(cx, cy - s * 0.32, cx + s * 0.48, cy, cx, cy + s * 0.32, cx - s * 0.48, cy,
                     fill="", outline=color, width=w, joinstyle="round", tags=tags)
    c.create_rectangle(cx - s * 0.38, cy + s * 0.6, cx + s * 0.38, cy + s * 0.95,
                       outline=color, width=w, tags=tags)
    _line(c, [cx, cy - s * 0.6, cx, cy - s * 0.32], color, size, tags, k=16)
    _line(c, [cx, cy + s * 0.32, cx, cy + s * 0.6], color, size, tags, k=16)
    _line(c, [cx + s * 0.48, cy, cx + s * 0.85, cy, cx + s * 0.85, cy - s * 0.78, cx + s * 0.38, cy - s * 0.78],
          color, size, tags, k=16)


def draw_braces(c, cx, cy, size, color, tags=()):
    """«Python»: фигурные скобки, нарисованные гладкими линиями."""
    s = size / 2
    for side in (-1, 1):
        x0 = cx + side * s * 0.25
        x1 = cx + side * s * 0.55
        x2 = cx + side * s * 0.85
        points = [x0, cy - s * 0.9, x1, cy - s * 0.9, x1, cy - s * 0.15, x2, cy,
                  x1, cy + s * 0.15, x1, cy + s * 0.9, x0, cy + s * 0.9]
        _line(c, points, color, size, tags, k=11, smooth=True)
    _circle(c, cx, cy, s * 0.09, tags, fill=color, outline=color)


def draw_nodes(c, cx, cy, size, color, tags=()):
    """«Компьютерные сети»: узлы, соединённые линиями."""
    s = size / 2
    nodes = [(-0.65, -0.55), (0.65, -0.6), (0.0, 0.05), (-0.55, 0.7), (0.7, 0.62)]
    links = [(0, 2), (1, 2), (2, 3), (2, 4), (0, 1), (3, 4)]
    for a, b in links:
        _line(c, [cx + nodes[a][0] * s, cy + nodes[a][1] * s, cx + nodes[b][0] * s, cy + nodes[b][1] * s],
              color, size, tags, k=16)
    for x, y in nodes:
        _circle(c, cx + x * s, cy + y * s, s * 0.2, tags, fill=color, outline=color)


def draw_cylinder(c, cx, cy, size, color, tags=()):
    """«Базы данных»: цилиндр из эллипсов и боковых линий."""
    s = size / 2
    w = _w(size, 14)
    rx, ry = s * 0.75, s * 0.25
    c.create_oval(cx - rx, cy - s * 0.85, cx + rx, cy - s * 0.85 + 2 * ry, outline=color, width=w, tags=tags)
    for dy in (0.05, 0.6):
        top = cy + dy * s - ry
        c.create_arc(cx - rx, top, cx + rx, top + 2 * ry, start=180, extent=180,
                     style="arc", outline=color, width=w, tags=tags)
    _line(c, [cx - rx, cy - s * 0.85 + ry, cx - rx, cy + s * 0.6], color, size, tags, k=14)
    _line(c, [cx + rx, cy - s * 0.85 + ry, cx + rx, cy + s * 0.6], color, size, tags, k=14)


# ---------------------------------------------------------------- украшения
def draw_speaker(c, cx, cy, size, color, tags=(), on=True):
    """Динамик: со звуковыми волнами (звук включён) или с крестиком (выключен)."""
    s = size / 2
    c.create_polygon(cx - s * 0.85, cy - s * 0.3, cx - s * 0.45, cy - s * 0.3, cx + s * 0.05, cy - s * 0.75,
                     cx + s * 0.05, cy + s * 0.75, cx - s * 0.45, cy + s * 0.3, cx - s * 0.85, cy + s * 0.3,
                     fill=color, outline=color, width=2, joinstyle="round", tags=tags)
    if on:
        for r in (0.4, 0.75):
            c.create_arc(cx - s * r + s * 0.15, cy - s * r, cx + s * r + s * 0.15, cy + s * r,
                         start=-50, extent=100, style="arc", outline=color, width=_w(size, 10), tags=tags)
    else:
        _line(c, [cx + s * 0.35, cy - s * 0.3, cx + s * 0.9, cy + s * 0.3], color, size, tags, k=10)
        _line(c, [cx + s * 0.35, cy + s * 0.3, cx + s * 0.9, cy - s * 0.3], color, size, tags, k=10)


def squiggle_points(x1, x2, y):
    """Точки волнистой «рукописной» черты (для меню и заставки)."""
    points = []
    steps = 24
    for i in range(steps + 1):
        x = x1 + (x2 - x1) * i / steps
        amp = 5 + 2 * math.sin(i * 0.7)          # амплитуда слегка «гуляет»
        points += [x, y + amp * math.sin(i * 1.15) + i * 0.15]
    return points


def draw_squiggle(c, x1, x2, y, color, width=4, tags=()):
    """Волнистая черта под заголовком меню."""
    c.create_line(*squiggle_points(x1, x2, y), fill=color, width=width, smooth=True,
                  capstyle="round", joinstyle="round", tags=tags)
