import random

import pytest

from frames import BLACK, WHITE, mix, mix_hsv, noise_1d, proportion_time, to_rgb


def test_to_rgb_reads_hex_and_names():
    assert to_rgb("#ff0000") == (1.0, 0.0, 0.0)
    assert to_rgb("white") == WHITE
    assert to_rgb((0.1, 0.2, 0.3)) == (0.1, 0.2, 0.3)


def test_mix_ends():
    assert mix(BLACK, WHITE, 0) == BLACK
    assert mix(BLACK, WHITE, 1) == WHITE
    assert mix(BLACK, WHITE, 0.5) == (0.5, 0.5, 0.5)


def test_mix_hsv_takes_the_short_way_around():
    # Red (hue 0) to magenta (hue 0.833) goes through hue ~0.917, not green
    mid = mix_hsv((1.0, 0.0, 0.0), (1.0, 0.0, 1.0), 0.5)
    assert mid[1] == pytest.approx(0)
    assert mid[0] == pytest.approx(1)
    assert 0 < mid[2] < 1


def test_mix_hsv_to_white_keeps_the_hue():
    mid = mix_hsv((1.0, 0.0, 0.0), WHITE, 0.5)
    assert mid[0] == pytest.approx(1)
    assert mid[1] == pytest.approx(mid[2])


def test_proportion_time_clamps():
    assert proportion_time(0.2, 0.6, 0.1) == 0
    assert proportion_time(0.2, 0.6, 0.4) == pytest.approx(0.5)
    assert proportion_time(0.2, 0.6, 0.9) == 1


def test_noise_is_in_range_smooth_and_seeded():
    one = noise_1d(random.Random("a"), 100)
    two = noise_1d(random.Random("a"), 100)
    values = [one(i / 4, 0.3) for i in range(400)]

    assert all(0 <= v <= 1 for v in values)
    assert max(abs(a - b) for a, b in zip(values, values[1:])) < 0.1
    assert values == [two(i / 4, 0.3) for i in range(400)]
