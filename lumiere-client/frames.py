# Plain float color math for animation frames.  A frame is a list of RGB
# tuples with channels from 0 to 1.  Colors are converted from hex (or
# coloraide) once per transition, so the per-frame work is cheap enough for a
# Pi 3 at 30 fps.
import colorsys
import math

from coloraide import Color

BLACK = (0.0, 0.0, 0.0)
WHITE = (1.0, 1.0, 1.0)


def to_rgb(color):
    """Hex string, color name or coloraide Color to an RGB tuple (0 - 1)."""
    if isinstance(color, tuple):
        return color
    c = color if isinstance(color, Color) else Color(color)
    c = c.convert("srgb")
    return tuple(clamp01(c.get(ch)) for ch in ("red", "green", "blue"))


def clamp01(value):
    return 0.0 if value < 0 else 1.0 if value > 1 else value


def smoothstep(t):
    t = clamp01(t)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    """Linear blend from a (t = 0) to b (t = 1)."""
    if t <= 0:
        return a
    if t >= 1:
        return b
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


def mix_hsv(a, b, t):
    """Blend through HSV, taking the short way around the hue circle.  A gray
    end keeps the other end's hue, so a color fades to white instead of
    spinning through the rainbow."""
    if t <= 0:
        return a
    if t >= 1:
        return b
    ha, sa, va = colorsys.rgb_to_hsv(*a)
    hb, sb, vb = colorsys.rgb_to_hsv(*b)
    if sa == 0:
        ha = hb
    if sb == 0:
        hb = ha
    dh = hb - ha
    if dh > 0.5:
        dh -= 1
    elif dh < -0.5:
        dh += 1
    return colorsys.hsv_to_rgb(
        (ha + dh * t) % 1, sa + (sb - sa) * t, va + (vb - va) * t
    )


def scale(c, k):
    """Change brightness by factor k."""
    return (c[0] * k, c[1] * k, c[2] * k)


def add_white(c, k):
    """Push a color toward white by k (0 - 1)."""
    return mix(c, WHITE, k)


def add_light(c, light):
    """Add light (an RGB) on top of a color, clamped."""
    return (
        min(c[0] + light[0], 1.0),
        min(c[1] + light[1], 1.0),
        min(c[2] + light[2], 1.0),
    )


def proportion_time(start, end, t):
    """Where t is within the window start - end, as 0 - 1.  Before the window
    it is 0, after it 1."""
    if t <= start:
        return 0.0
    if t >= end:
        return 1.0
    return (t - start) / (end - start)


class ValueNoise:
    """Seeded smooth 1D noise with values from 0 to 1.  Random values sit on
    whole numbers and are smoothly interpolated between; it wraps every
    `period` units."""

    def __init__(self, rng, period=64):
        self.period = period
        self.values = [rng.random() for _ in range(period)]

    def __call__(self, x):
        i = math.floor(x)
        f = smoothstep(x - i)
        a = self.values[i % self.period]
        b = self.values[(i + 1) % self.period]
        return a + (b - a) * f


def noise_1d(rng, n, feature=8, octaves=2):
    """A noise function over n pixels, with features about `feature` pixels
    wide.  Returns f(x, drift) -> 0 - 1, where drift slides the pattern."""
    layers = [ValueNoise(rng) for _ in range(octaves)]
    offsets = [rng.uniform(0, 64) for _ in range(octaves)]

    def noise(x, drift=0.0):
        total = 0.0
        weight = 0.0
        amp = 1.0
        freq = 1.0 / feature
        for layer, offset in zip(layers, offsets):
            total += layer(x * freq + offset + drift) * amp
            weight += amp
            amp *= 0.5
            freq *= 2
        return total / weight

    return noise
