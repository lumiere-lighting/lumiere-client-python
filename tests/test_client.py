import pytest

import animate
import client
from utils import color_to_pixel, spread_colors
from coloraide import Color


@pytest.fixture(autouse=True)
def reset_client(monkeypatch, strip):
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
