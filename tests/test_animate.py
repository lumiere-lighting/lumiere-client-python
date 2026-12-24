import pytest

import animate
from frames import to_rgb
from utils import spread_colors

ALL = list(animate.REGISTRY.values())
N = 30


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(animate.time, "sleep", lambda s: None)


def colors():
    start = spread_colors(["#ff0000", "#ffffff"], N, "a", 2)
    end = spread_colors(["#007a3d", "#ce1126", "blue"], N, "b", 2)
    return start, end


@pytest.mark.parametrize("anim", ALL, ids=lambda a: a.name)
def test_frames_are_in_range_and_end_on_the_end_colors(anim):
    start, end = colors()
    result = list(animate.frames(anim, start, end, "test-id", framerate=10))

    assert len(result) >= anim.length * 10 - 3
    for _, frame in result:
        assert len(frame) == N
        for pixel in frame:
            assert len(pixel) == 3
            assert all(0 <= c <= 1 for c in pixel), pixel
    assert result[-1][1] == [to_rgb(c) for c in end]


@pytest.mark.parametrize("anim", ALL, ids=lambda a: a.name)
def test_frame_times_increase_and_match_the_length(anim):
    start, end = colors()
    times = [t for t, _ in animate.frames(anim, start, end, "x", framerate=10)]

    assert times == sorted(times)
    assert times[-1] == pytest.approx(anim.length, abs=0.3)


@pytest.mark.parametrize("anim", ALL, ids=lambda a: a.name)
def test_same_id_gives_the_same_frames(anim):
    start, end = colors()
    one = list(animate.frames(anim, start, end, "same", framerate=10))
    two = list(animate.frames(anim, start, end, "same", framerate=10))

    assert one == two


@pytest.mark.parametrize(
    "name", ["fade_random", "sparkle_fade", "hsv_drift", "noise_bloom", "shockwave"]
)
def test_different_ids_give_different_frames(name):
    anim = animate.REGISTRY[name]
    start, end = colors()
    one = list(animate.frames(anim, start, end, "one", framerate=10))
    two = list(animate.frames(anim, start, end, "two", framerate=10))

    assert one != two


def test_animations_dont_touch_the_global_random_state():
    import random

    start, end = colors()  # spread_colors seeds the global random itself
    random.seed(5)
    expected = random.random()
    random.seed(5)
    list(animate.frames(animate.REGISTRY["fade_random"], start, end, "x"))

    assert random.random() == expected


def test_enabled_animations_are_registered_and_unique():
    names = [a.name for a in animate.ANIMATIONS]
    assert len(names) == len(set(names))
    assert all(animate.REGISTRY[n] is a for n, a in zip(names, animate.ANIMATIONS))


class Recorder:
    def __init__(self):
        self.frames = []

    def show(self, frame):
        self.frames.append(frame)


def test_play_shows_every_frame_and_returns_work_times():
    anim = animate.REGISTRY["crossfade"]
    start, end = colors()
    output = Recorder()

    work = animate.play(anim, start, end, "x", output, framerate=10)

    expected = [f for _, f in animate.frames(anim, start, end, "x", framerate=10)]
    assert output.frames == expected
    assert len(work) == len(expected)


def test_play_sleeps_about_one_interval_per_frame(monkeypatch):
    clock = [0.0]
    sleeps = []

    def sleep(s):
        sleeps.append(s)
        clock[0] += s

    monkeypatch.setattr(animate.time, "sleep", sleep)
    monkeypatch.setattr(animate.time, "perf_counter", lambda: clock[0])
    start, end = colors()

    animate.play(animate.REGISTRY["crossfade"], start, end, "x", Recorder(), framerate=10, speed=2)

    assert sum(sleeps) == pytest.approx(len(sleeps) * 0.05, rel=0.2)
