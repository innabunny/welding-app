"""Детерминированный тестовый импульс для проверки графика, НЕ режим сварки.

Искусственная трапеция (не осциллограмма EWM): при 1 Гц и шаге 100 мс
можно увидеть и фронты, и плато, и базовый ток. Реальная аппаратная
телеметрия может содержать гораздо более высокие частоты.
"""

import math
from typing import Iterator

SAMPLE_HZ = 10
BASE_A = 70.0
PEAK_A = 220.0
FREQUENCY_HZ = 1.0


def current_at(seconds: float, frequency_hz: float = FREQUENCY_HZ) -> float:
    """Трапецеидальный импульс: подъём 10%, плато 25%, спад 10%."""
    phase = (seconds * frequency_hz) % 1.0
    delta = PEAK_A - BASE_A
    if phase < 0.10:
        return BASE_A + delta * phase / 0.10
    if phase < 0.35:
        return PEAK_A
    if phase < 0.45:
        return PEAK_A - delta * (phase - 0.35) / 0.10
    return BASE_A


def samples(seconds: int = 60, frequency_hz: float = FREQUENCY_HZ) -> Iterator[tuple[float, float, float]]:
    """(смещение, ток, напряжение); 10 независимых замеров в секунду."""
    for index in range(seconds * SAMPLE_HZ):
        t = index / SAMPLE_HZ
        current = current_at(t, frequency_hz)
        # Малый детерминированный шум для более правдоподобного графика.
        current += 0.6 * math.sin(index * 2.1)
        voltage = 10.8 + (current - BASE_A) / (PEAK_A - BASE_A) * 2.4 + 0.05 * math.cos(index)
        yield t, round(current, 2), round(voltage, 2)
