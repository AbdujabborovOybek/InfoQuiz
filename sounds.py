"""Звуки ИнфоКвиза: синтез WAV-файлов и проигрывание без ожидания.

Звуки не хранятся в папке игры. При первом запуске они «синтезируются»
модулями wave, struct и math (синусы с огибающей, шум для скрипа мела)
и сохраняются во временную папку системы. Проигрывание не блокирует
игру; если звук недоступен, игра молча продолжает работать.
"""

import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

RATE = 22050                      # частота дискретизации, Гц
SOUND_DIR = os.path.join(tempfile.gettempdir(), "InfoQuiz_sounds")


# ---------------------------------------------------------------- синтез
def _tone(freq, duration, amp=0.5, partials=(1.0, 0.4, 0.15), attack=0.008, decay=6.0,
          glide=0.0):
    """Нота: сумма гармоник с быстрой атакой и экспоненциальным затуханием.

    glide - во сколько раз частота изменится к концу ноты (0 - без изменения).
    """
    samples = []
    total = sum(partials)
    phase = 0.0
    count = int(RATE * duration)
    for i in range(count):
        t = i / RATE
        f = freq * (1 + glide * i / count)
        phase += 2 * math.pi * f / RATE
        envelope = min(1.0, t / attack) * math.exp(-decay * t)
        value = 0.0
        for k, a in enumerate(partials):
            value += a * math.sin(phase * (k + 1))
        samples.append(amp * envelope * value / total)
    return samples


def _noise(duration, amp, low=0.08, high=0.45, sweep=0.0, seed=1, grain=0.0):
    """Полосовой шум: разность двух сглаживающих фильтров.

    low/high - коэффициенты фильтров (чем больше, тем выше частоты),
    sweep - насколько поднимается полоса к концу (для «вжух»),
    grain - глубина дрожания громкости (для скрипа мела).
    """
    rnd = random.Random(seed)
    samples = []
    slow = fast = 0.0
    count = int(RATE * duration)
    for i in range(count):
        x = rnd.uniform(-1, 1)
        k = i / count
        fast += (min(0.95, high + sweep * k)) * (x - fast)
        slow += (min(0.9, low + sweep * k * 0.5)) * (x - slow)
        envelope = math.sin(math.pi * k)                       # плавно вверх и вниз
        if grain:
            envelope *= 1 - grain * (0.5 + 0.5 * math.sin(2 * math.pi * 41 * i / RATE + rnd.random()))
        samples.append(amp * envelope * (fast - slow) * 2.5)
    return samples


def _mix(parts, length=None):
    """Смешать звуки: parts - список (начало в секундах, отсчёты)."""
    end = max(int(start * RATE) + len(s) for start, s in parts)
    out = [0.0] * (length or end)
    for start, s in parts:
        offset = int(start * RATE)
        for i, v in enumerate(s):
            if offset + i < len(out):
                out[offset + i] += v
    return out


def _write(path, samples):
    """Записать моно WAV 16 бит."""
    frames = bytearray()
    for v in samples:
        frames += struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32000))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))


def _make(name):
    """Отсчёты звука по его имени."""
    if name == "chalk":        # скрип мела: короткие зернистые всплески шума
        return _mix([(0.0, _noise(0.09, 0.32, 0.25, 0.85, seed=3, grain=0.7)),
                     (0.07, _noise(0.08, 0.22, 0.3, 0.9, seed=4, grain=0.7))])
    if name == "ding":         # колокольчик
        return _tone(1318, 0.7, 0.45, (1.0, 0.0, 0.35, 0.0, 0.12), decay=5.0)
    if name == "click":
        return _mix([(0.0, _tone(1700, 0.035, 0.3, (1.0, 0.3), decay=90)),
                     (0.0, _noise(0.02, 0.08, 0.3, 0.9, seed=5))])
    if name == "correct":      # две ноты вверх
        return _mix([(0.0, _tone(784, 0.16, 0.4, decay=14)),
                     (0.1, _tone(1046, 0.3, 0.4, decay=9))])
    if name == "wrong":        # мягкое низкое жужжание
        return _tone(150, 0.36, 0.32, (1.0, 0.5, 0.33, 0.25), attack=0.02, decay=6, glide=-0.12)
    if name == "tick":
        return _tone(2100, 0.03, 0.14, (1.0,), decay=120)
    if name == "timeup":
        return _mix([(0.0, _tone(523, 0.18, 0.35, decay=10)),
                     (0.16, _tone(392, 0.4, 0.35, (1.0, 0.5, 0.3), decay=6))])
    if name == "fifty":        # «вжух»: шум с поднимающейся полосой
        return _noise(0.32, 0.4, 0.02, 0.12, sweep=0.6, seed=7)
    if name == "skip":         # быстрый подъём тона
        return _tone(420, 0.18, 0.32, (1.0, 0.3), decay=10, glide=1.2)
    if name == "victory":      # арпеджио до-мажор, меньше 1.2 с
        notes = [(0.0, 523), (0.11, 659), (0.22, 784)]
        parts = [(start, _tone(f, 0.2, 0.32, decay=10)) for start, f in notes]
        parts.append((0.33, _tone(1046, 0.7, 0.38, (1.0, 0.45, 0.2), decay=4)))
        return _mix(parts)
    if name == "gameover":     # ноты вниз
        notes = [(0.0, 392), (0.2, 330), (0.4, 262)]
        parts = [(start, _tone(f, 0.24, 0.3, (1.0, 0.4, 0.2), decay=7)) for start, f in notes]
        parts.append((0.6, _tone(196, 0.45, 0.3, (1.0, 0.4, 0.2), decay=5)))
        return _mix(parts)
    if name == "record":       # «искорки»: короткие высокие ноты
        rnd = random.Random(11)
        parts = [(i * 0.07, _tone(rnd.choice((1568, 1760, 2093, 2349, 2637)), 0.18, 0.22,
                                  (1.0, 0.0, 0.2), decay=18)) for i in range(7)]
        return _mix(parts)
    raise ValueError(name)


NAMES = ["chalk", "ding", "click", "correct", "wrong", "tick", "timeup",
         "fifty", "skip", "victory", "gameover", "record"]


def ensure_sounds():
    """Создать недостающие WAV-файлы. Возвращает словарь имя -> путь."""
    paths = {}
    try:
        os.makedirs(SOUND_DIR, exist_ok=True)
        for name in NAMES:
            path = os.path.join(SOUND_DIR, name + ".wav")
            if not os.path.exists(path):
                _write(path, _make(name))
            paths[name] = path
    except OSError:
        return {}       # нет прав на запись - играем без звука
    return paths


# ---------------------------------------------------------------- проигрывание
class SoundPlayer:
    """Проигрыватель коротких звуков. sound=False - полная тишина (для тестов).

    muted - выключено пользователем кнопкой с динамиком.
    """

    def __init__(self, sound=True):
        self.enabled = sound
        self.muted = False
        self.paths = ensure_sounds() if sound else {}

    def toggle(self):
        """Включить или выключить звук. Возвращает новое состояние muted."""
        self.muted = not self.muted
        return self.muted

    def play(self, name):
        """Проиграть звук, не дожидаясь его окончания. Ошибки не мешают игре."""
        if not self.enabled or self.muted or name not in self.paths:
            return
        path = self.paths[name]
        try:
            if sys.platform.startswith("win"):
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            elif sys.platform == "darwin":
                subprocess.Popen(["afplay", path], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            else:
                for player in ("paplay", "aplay"):
                    if shutil.which(player):
                        subprocess.Popen([player, path], stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
                        break
        except Exception:
            pass        # звук - необязательная часть игры
