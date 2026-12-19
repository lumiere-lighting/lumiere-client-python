import pytest

import animate
from utils import spread_colors


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(animate.time, "sleep", lambda s: None)


@pytest.mark.parametrize("animation", animate.all_animations, ids=lambda a: a.__name__)
def test_animation_sends_frames_in_range(strip, animation):
    n = strip.numPixels()
    start = spread_colors(["#ff0000", "#ffffff"], n, "a", 2)
    end = spread_colors(["#007a3d", "#ce1126"], n, "b", 2)

    animation(start, end, strip, "test-id", framerate=10, gamma_correction=2.3)

    assert strip.shows > 0
    for frame in strip.frames:
        assert all(0 <= p <= 0xFFFFFF for p in frame)
