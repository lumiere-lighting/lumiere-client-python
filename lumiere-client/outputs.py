# Where animation frames go.  An output is anything with show(frame), where
# a frame is a list of RGB tuples (0 - 1), see frames.py.
import shutil
import sys

from utils import channel_to_byte, pack_color


class StripOutput:
    """Sends frames to an rpi_ws281x strip (or a fake one in tests)."""

    def __init__(self, strip, gamma_correction):
        self.strip = strip
        self.gamma_correction = gamma_correction

    def show(self, frame):
        g = self.gamma_correction
        for i, (r, gr, b) in enumerate(frame):
            self.strip.setPixelColor(
                i,
                pack_color(
                    channel_to_byte(r, g), channel_to_byte(gr, g), channel_to_byte(b, g)
                ),
            )
        self.strip.show()


class TerminalOutput:
    """Draws frames in a truecolor terminal, one block per pixel, redrawn in
    place.  No gamma correction: a screen already shows sRGB."""

    def __init__(self, stream=None, width=None, wide=False, status=True):
        self.stream = stream or sys.stdout
        self.width = width
        self.wide = wide
        self.status = status
        self.label = ""
        self.lines = 0

    def columns(self):
        width = self.width or shutil.get_terminal_size((80, 24)).columns
        cell = 2 if self.wide else 1
        return max(1, width // cell)

    def show(self, frame):
        cell = "██" if self.wide else "█"
        per_line = self.columns()
        rows = []
        for start in range(0, len(frame), per_line):
            row = []
            for r, g, b in frame[start : start + per_line]:
                row.append(
                    f"\x1b[38;2;{channel_to_byte(r, 0)};{channel_to_byte(g, 0)};"
                    f"{channel_to_byte(b, 0)}m{cell}"
                )
            rows.append("".join(row) + "\x1b[0m\x1b[K")
        if self.status:
            rows.append(f"\x1b[2m{self.label}\x1b[0m\x1b[K")

        out = []
        if self.lines > 1:
            out.append(f"\x1b[{self.lines - 1}F")
        out.append("\r")
        out.append("\n".join(rows))
        self.stream.write("".join(out))
        self.stream.flush()
        self.lines = len(rows)

    def finish(self):
        """Move below the drawing so the next output starts on a new line."""
        if self.lines:
            self.stream.write("\n")
            self.stream.flush()
        self.lines = 0
