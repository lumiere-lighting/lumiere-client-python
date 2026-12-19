import sys
import types

import pytest


class FakeStrip:
    """Stands in for rpi_ws281x.PixelStrip: records pixels and show() calls."""

    def __init__(self, num=10, *args, **kwargs):
        self.args = (num, *args)
        self.kwargs = kwargs
        self.pixels = [None] * num
        self.shows = 0
        self.frames = []
        self.begun = False

    def begin(self):
        self.begun = True

    def numPixels(self):
        return len(self.pixels)

    def setPixelColor(self, i, color):
        self.pixels[i] = color

    def getPixelColor(self, i):
        return self.pixels[i]

    def show(self):
        self.shows += 1
        self.frames.append(list(self.pixels))


@pytest.fixture
def strip():
    return FakeStrip(10)


@pytest.fixture
def fake_rpi_ws281x(monkeypatch):
    """Install a fake rpi_ws281x module (the real one only builds on a Pi)."""
    module = types.ModuleType("rpi_ws281x")
    module.PixelStrip = FakeStrip
    module.ws = types.SimpleNamespace(
        **{
            f"WS2811_STRIP_{t.upper()}": f"const-{t}"
            for t in ("rgb", "rbg", "grb", "gbr", "brg", "bgr")
        }
    )
    monkeypatch.setitem(sys.modules, "rpi_ws281x", module)
    return module
