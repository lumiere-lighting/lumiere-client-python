import io

from outputs import StripOutput, TerminalOutput
from utils import pack_color


def test_strip_output_packs_and_shows(strip):
    output = StripOutput(strip, gamma_correction=0)
    frame = [(1.0, 0.0, 0.0)] * 5 + [(0.0, 0.0, 0.0)] * 5

    output.show(frame)

    assert strip.shows == 1
    assert strip.frames[0][:5] == [pack_color(255, 0, 0)] * 5
    assert strip.frames[0][5:] == [0] * 5


def test_strip_output_applies_gamma(strip):
    StripOutput(strip, gamma_correction=2.3).show([(0.5, 0.5, 0.5)] * 10)
    value = strip.frames[0][0] & 0xFF
    assert 0 < value < 128


def test_terminal_output_draws_and_redraws_in_place():
    stream = io.StringIO()
    output = TerminalOutput(stream=stream, width=4)
    frame = [(1.0, 0.0, 0.0)] * 6

    output.show(frame)
    first = stream.getvalue()
    output.show(frame)
    second = stream.getvalue()[len(first):]

    assert "\x1b[38;2;255;0;0m█" in first
    # 6 pixels in 4 columns is 2 rows, plus the status line
    assert output.lines == 3
    assert second.startswith("\x1b[2F")
