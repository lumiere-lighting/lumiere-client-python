from coloraide import Color

from utils import (
    color_to_pixel,
    create_strip,
    gamma_correct,
    pack_color,
    spread_colors,
    strip_off,
    strip_set_colors,
)


def test_pack_color():
    assert pack_color(0xAB, 0xCD, 0xEF) == 0xABCDEF
    assert pack_color(0, 0, 0) == 0


def test_gamma_correct_off_and_on():
    assert gamma_correct(0.5, 0) == 0.5
    assert gamma_correct(0.5, 2) == 0.25


def test_color_to_pixel_without_gamma():
    assert color_to_pixel(Color("#ff8000"), 0) == 0xFF8000


def test_color_to_pixel_clamps_out_of_range_channels():
    # Out of range values must not spill into the neighbouring channel
    assert color_to_pixel(Color("srgb", [1.2, -0.1, 0.5]), 0) == 0xFF0080


def test_strip_set_colors_accepts_hex_and_color(strip):
    strip_set_colors(strip, ["#ff0000", Color("#00ff00")], 0)
    assert strip.pixels[:2] == [0xFF0000, 0x00FF00]
    assert strip.shows == 0


def test_spread_colors_is_deterministic_and_full_length():
    a = spread_colors(["#ff0000", "#00ff00"], 25, "some-id", 3)
    b = spread_colors(["#ff0000", "#00ff00"], 25, "some-id", 3)
    assert a == b
    assert len(a) == 25
    assert set(a) == {"#ff0000", "#00ff00"}


def test_strip_off_blanks_every_pixel_and_waits(strip):
    strip_set_colors(strip, ["#ffffff"] * strip.numPixels(), 0)
    sleeps = []

    strip_off(strip, 2.3, sleep=sleeps.append)

    assert strip.pixels == [0] * strip.numPixels()
    assert strip.shows == 1
    assert len(sleeps) == 1 and sleeps[0] > 0


def test_create_strip_maps_strip_type_and_begins(fake_rpi_ws281x):
    config = {
        "pixel_length": 50,
        "gpio_channel": 18,
        "dma_channel": 10,
        "brightness": 180,
        "strip_type": "grb",
    }

    strip = create_strip(config)

    assert strip.begun
    assert strip.args == (50, 18)
    assert strip.kwargs["dma"] == 10
    assert strip.kwargs["brightness"] == 180
    assert strip.kwargs["strip_type"] == "const-grb"
