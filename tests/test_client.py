import pytest

import animate
import client
from utils import color_to_pixel, spread_colors
from coloraide import Color


class FakeTimer:
    """Stands in for threading.Timer: tests fire it by hand."""

    made = []

    def __init__(self, delay, function):
        self.delay = delay
        self.function = function
        self.started = False
        self.cancelled = False
        FakeTimer.made.append(self)

    def start(self):
        self.started = True

    def cancel(self):
        self.cancelled = True


@pytest.fixture(autouse=True)
def reset_client(monkeypatch, strip):
    monkeypatch.setattr(FakeTimer, "made", [])
    monkeypatch.setattr(client.threading, "Timer", FakeTimer)
    monkeypatch.setattr(client, "refresh_timer", None)
    monkeypatch.setitem(client.config, "refresh_delay", 5)
    monkeypatch.setattr(animate.time, "sleep", lambda s: None)
    monkeypatch.setattr(client, "pixel_strip", strip)
    monkeypatch.setattr(client, "previous_lights", None)
    monkeypatch.setattr(client, "previous_spread", None)
    monkeypatch.setitem(client.config, "pixel_length", strip.numPixels())
    monkeypatch.setitem(client.config, "frame_rate", 10)


def expected_pixels(lights, n):
    spread = spread_colors(
        lights["colors"], n, lights["id"], client.config["max_spread"]
    )
    gamma = client.config["gamma_correction"]
    return [color_to_pixel(Color(c), gamma) for c in spread]


def test_lights_ends_on_the_exact_final_colors(strip):
    first = {"id": "one", "colors": ["#ff0000", "#ffffff"]}
    second = {"id": "two", "colors": ["#007a3d", "#ce1126"]}

    client.lights(first)
    assert strip.frames[-1] == expected_pixels(first, strip.numPixels())

    client.lights(second)
    assert strip.frames[-1] == expected_pixels(second, strip.numPixels())
    assert not client.strip_lock.locked()


def test_lights_skips_an_unchanged_set(strip):
    lights = {"id": "same", "colors": ["#ff0000"]}
    client.lights(lights)
    shows = strip.shows

    client.lights(lights)

    assert strip.shows == shows


def test_handle_stop_shuts_down_with_the_strip_lock(monkeypatch, strip):
    calls = []
    monkeypatch.setattr(client, "shutdown", lambda *args: calls.append(args))

    client.handle_stop(15, None)

    assert calls == [(strip, client.strip_lock, client.config["gamma_correction"])]


def test_lights_refreshes_once_after_a_change(strip):
    lights = {"id": "one", "colors": ["#ff0000", "#ffffff"]}
    client.lights(lights)

    [timer] = FakeTimer.made
    assert timer.started and timer.daemon and timer.delay == 5

    shows = strip.shows
    timer.function()

    assert strip.shows == shows + 1
    assert strip.frames[-1] == expected_pixels(lights, strip.numPixels())
    assert len(FakeTimer.made) == 1


def test_new_lights_cancel_the_pending_refresh():
    client.lights({"id": "one", "colors": ["#ff0000"]})
    client.lights({"id": "two", "colors": ["#00ff00"]})

    first, second = FakeTimer.made
    assert first.cancelled
    assert second.started and not second.cancelled


def test_unchanged_lights_keep_the_pending_refresh():
    lights = {"id": "same", "colors": ["#ff0000"]}
    client.lights(lights)
    client.lights(lights)

    [timer] = FakeTimer.made
    assert not timer.cancelled


def test_zero_delay_turns_the_refresh_off(monkeypatch):
    monkeypatch.setitem(client.config, "refresh_delay", 0)
    client.lights({"id": "one", "colors": ["#ff0000"]})
    assert FakeTimer.made == []


def test_main_shows_the_last_colors_again_on_a_retry(monkeypatch, strip):
    lights = {"id": "one", "colors": ["#ff0000", "#ffffff"]}
    client.lights(lights)
    new_strip = type(strip)(strip.numPixels())
    monkeypatch.setattr(client, "create_strip", lambda config: new_strip)
    monkeypatch.setattr(client.signal, "signal", lambda *args: None)
    monkeypatch.setattr(client.sio, "connect", lambda url: None)
    monkeypatch.setattr(client.sio, "wait", lambda: None)

    client.main()

    assert new_strip.frames == [expected_pixels(lights, strip.numPixels())]
