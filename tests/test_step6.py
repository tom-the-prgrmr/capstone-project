import numpy as np

from src.eval.skin_tone import ita, wilson_interval


def test_ita_is_higher_for_lighter_skin():
    # mặt giả lập: mắt ở (30,40) và (70,40), mũi (50,60), khóe miệng (35,80) và (65,80)
    face = np.array([10, 10, 80, 90, 30, 40, 70, 40, 50, 60, 35, 80, 65, 80, 1.0], np.float32)
    light = np.full((100, 100, 3), (190, 205, 235), np.uint8)  # BGR
    dark = np.full((100, 100, 3), (40, 55, 85), np.uint8)
    assert ita(light, face) > 41 and ita(dark, face) < 10


def test_wilson_interval_contains_the_rate():
    low, high = wilson_interval(11, 1699)
    assert 0 < low < 11 / 1699 < high < 0.02
    assert wilson_interval(0, 50)[0] == 0
