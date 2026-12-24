# Transitions from one set of colors to the next.
#
# An animation only works out frames: build() gets the start and end colors
# (lists of RGB tuples, see frames.py) and a seeded random generator, and
# returns phases.  Each phase has a share of the animation's length, an
# easing, and render(t) -> frame for t from 0 to 1.  frames() turns that into
# timed frames, and play() shows them on an output (the strip, or a terminal,
# see outputs.py) at the frame rate.
#
# To add an animation, write a function decorated with @animation and add it
# to ANIMATIONS at the bottom.  Preview it with:
#   uv run lumiere-client/cli.py preview <name>
import math
import random
import time
from dataclasses import dataclass
from typing import Callable

# See easing functions:
# https://github.com/semitable/easing-functions/blob/master/easing_functions/__init__.py
from easing_functions import (
    CubicEaseIn,
    CubicEaseInOut,
    CubicEaseOut,
    LinearInOut,
    QuadEaseInOut,
    QuadEaseOut,
    SineEaseInOut,
)
from frames import (
    BLACK,
    WHITE,
    add_white,
    clamp01,
    mix,
    mix_hsv,
    noise_1d,
    proportion_time,
    scale,
    smoothstep,
    to_rgb,
)


@dataclass
class Phase:
    share: float
    easing: type
    render: Callable[[float], list]


@dataclass
class Animation:
    name: str
    length: float
    build: Callable[[list, list, random.Random], list]

    @property
    def description(self):
        doc = (self.build.__doc__ or "").strip()
        return " ".join(doc.split())


# Every animation, by name, including ones not in ANIMATIONS
REGISTRY = {}


def animation(name, length):
    """Register a build function as an animation."""

    def register(build):
        anim = Animation(name, length, build)
        REGISTRY[name] = anim
        return anim

    return register


def frames(anim, start_colors, end_colors, id, framerate=30, length=None):
    """Yield (seconds, frame) for an animation.  Frames are worked out as they
    are asked for.  The last frame is exactly the end colors."""
    start = [to_rgb(c) for c in start_colors]
    end = [to_rgb(c) for c in end_colors]
    rng = random.Random(f"{id}-{anim.name}")
    phases = anim.build(start, end, rng)
    length = anim.length if length is None else length
    total_share = sum(p.share for p in phases)

    elapsed = 0.0
    for phase in phases:
        count = max(1, math.floor(length * phase.share / total_share * framerate))
        ease = phase.easing()
        for i in range(count):
            yield elapsed + i / framerate, phase.render(ease(i / count))
        elapsed += count / framerate
    yield elapsed, list(end)


def play(anim, start_colors, end_colors, id, output, framerate=30, speed=1.0):
    """Show an animation on an output in real time.  Returns how long each
    frame took to work out and show, in seconds."""
    interval = 1 / framerate / speed
    deadline = time.perf_counter()
    work = []
    it = frames(anim, start_colors, end_colors, id, framerate=framerate)
    while True:
        began = time.perf_counter()
        try:
            _, frame = next(it)
        except StopIteration:
            break
        output.show(frame)
        now = time.perf_counter()
        work.append(now - began)

        # Sleep to the next frame's deadline.  If we're behind, don't try to
        # catch up by skipping; just start the next frame right away.
        deadline = max(deadline + interval, now)
        time.sleep(max(deadline - now, 0.001))
    return work


# --- Helpers for animations ---


def oriented(rng, n):
    """Seeded direction: index i -> position from the start end."""
    if rng.random() < 0.5:
        return lambda i: i
    return lambda i: n - 1 - i


# --- Animations ---


@animation("crossfade", 5)
def crossfade(start, end, rng):
    """Every pixel fades straight from old to new."""
    return [Phase(1, CubicEaseInOut, lambda t: [mix(a, b, t) for a, b in zip(start, end)])]


@animation("fade_out_in", 5)
def fade_out_in(start, end, rng):
    """Everything fades to black, then up to the new colors."""
    return [
        Phase(1, CubicEaseInOut, lambda t: [scale(a, 1 - t) for a in start]),
        Phase(1, CubicEaseInOut, lambda t: [scale(b, t) for b in end]),
    ]


@animation("roll_out_in", 5)
def roll_out_in(start, end, rng):
    """Black rolls along the strip over the old colors, then the new colors
    roll in behind it."""
    n = len(start)

    def out(t):
        distance = math.floor(n * t)
        return [BLACK if i <= distance else start[i] for i in range(n)]

    def back(t):
        distance = math.floor(n * t)
        return [end[i] if i <= distance else BLACK for i in range(n)]

    return [Phase(1, CubicEaseInOut, out), Phase(1, CubicEaseInOut, back)]


@animation("fade_random", 6)
def fade_random(start, end, rng):
    """Pixels fade out to black at random times, then fade in to the new
    colors at random times."""
    n = len(start)
    out_end = [rng.uniform(0.1, 1) for _ in range(n)]
    in_start = [rng.uniform(0, 0.9) for _ in range(n)]

    def out(t):
        return [mix(start[i], BLACK, proportion_time(0, out_end[i], t)) for i in range(n)]

    def back(t):
        return [mix(BLACK, end[i], proportion_time(in_start[i], 1, t)) for i in range(n)]

    return [Phase(1, CubicEaseInOut, out), Phase(1, CubicEaseInOut, back)]


@animation("roll_around", 7)
def roll_around(start, end, rng):
    """The old colors roll up into a short window that loops around the strip,
    turns into the new colors, then unrolls into them."""
    n = len(start)
    times = 3
    window = min(10, n)
    edge = 3.0  # pixels each edge fades over

    def soft(inside, width):
        """1 inside the lit region, fading to 0 over `width` pixels outside."""
        if inside >= 0:
            return 1.0
        if width <= 0:
            return 0.0
        return smoothstep(1 + inside / width)

    def render(trail, lead, trail_edge, lead_edge, colors):
        # The lit region is [trail, lead) in unwrapped positions; each pixel
        # takes the brightest of its copies one lap apart.
        lap = math.floor(trail / n)
        frame = []
        for i in range(n):
            k = 0.0
            for x in (i + (lap - 1) * n, i + lap * n, i + (lap + 1) * n):
                k = max(
                    k,
                    min(soft(x - trail, trail_edge), soft(lead - 1 - x, lead_edge)),
                )
            frame.append(scale(colors[i], k) if k < 1 else colors[i])
        return frame

    # Roll up: the back edge eats the strip from pixel 0 while the front stays
    # at the end, until the colors are a window, which then loops around.
    roll_to = times * n - window

    def roll_up(t):
        trail = t * roll_to
        lead = max(trail + window, n)
        lead_edge = edge * clamp01((trail + window - n) / edge)
        return render(trail, lead, edge, lead_edge, start)

    # Unroll: the window keeps looping from where it was, changes to the new
    # colors, and on its last lap its back edge stops so it fills the strip.
    begin = times * n
    stop = begin + (times - 1) * n

    def unroll(t):
        lead = begin + t * times * n
        trail = min(lead - window, stop)
        trail_edge = edge * clamp01((stop - (lead - window)) / edge)
        colors = [mix(a, b, smoothstep(t / 0.15)) for a, b in zip(start, end)]
        return render(trail, lead, trail_edge, edge, colors)

    return [Phase(1, CubicEaseIn, roll_up), Phase(1, CubicEaseOut, unroll)]


@animation("sparkle_fade", 6)
def sparkle_fade(start, end, rng):
    """Each pixel sparkles white and fades to black at a random time, then the
    pixels come back one by one, each with a sparkle before settling on its new
    color."""
    n = len(start)
    sparkle = 0.85
    out_at = [rng.uniform(0, 0.7) for _ in range(n)]
    in_at = [rng.uniform(0, 0.7) for _ in range(n)]

    def out(t):
        frame = []
        for i in range(n):
            u = proportion_time(out_at[i], out_at[i] + 0.3, t)
            if u < 0.2:
                frame.append(add_white(start[i], sparkle * u / 0.2))
            else:
                k = (u - 0.2) / 0.8
                frame.append(scale(add_white(start[i], sparkle * (1 - k)), (1 - k) ** 2))
        return frame

    def back(t):
        frame = []
        for i in range(n):
            u = proportion_time(in_at[i], in_at[i] + 0.3, t)
            if u < 0.2:
                frame.append(scale(add_white(end[i], sparkle), u / 0.2))
            else:
                frame.append(add_white(end[i], sparkle * (1 - smoothstep((u - 0.2) / 0.8))))
        return frame

    return [Phase(1, LinearInOut, out), Phase(1, LinearInOut, back)]


@animation("close_open", 6)
def close_open(start, end, rng):
    """Black closes in from both ends to the center, then the new colors open
    out from the center."""
    n = len(start)
    half = (n - 1) / 2
    edge = max(2.0, n / 25)
    from_end = [min(i, n - 1 - i) for i in range(n)]
    from_center = [abs(i - half) for i in range(n)]

    def close(t):
        p = t * (half + edge)
        return [scale(start[i], smoothstep((from_end[i] - p + edge) / edge)) for i in range(n)]

    def open_(t):
        q = t * (half + edge)
        return [scale(end[i], smoothstep((q - from_center[i]) / edge)) for i in range(n)]

    return [Phase(1, CubicEaseInOut, close), Phase(1, CubicEaseInOut, open_)]


@animation("hsv_drift", 9)
def hsv_drift(start, end, rng):
    """Each pixel slowly drifts around the color wheel from old to new, starting
    at a random time and taking a random while."""
    n = len(start)
    begin = [rng.uniform(0, 0.55) for _ in range(n)]
    span = [rng.uniform(0.35, 1 - b) for b in begin]

    def render(t):
        return [
            mix_hsv(start[i], end[i], smoothstep(proportion_time(begin[i], begin[i] + span[i], t)))
            for i in range(n)
        ]

    return [Phase(1, LinearInOut, render)]


def comet_frame(base_before, base_after, head, pos, tail, intensity=1.0):
    """One frame of a comet whose head is at `head` (in positions).  Pixels the
    head has passed show base_after.  pos maps index -> position."""
    frame = []
    for i in range(len(base_before)):
        x = pos(i)
        behind = head - x
        c = mix(base_before[i], base_after[i], clamp01(behind / 2))
        if 0 <= behind < tail:
            glow = (1 - behind / tail) ** 2
        elif -1.5 < behind < 0:
            glow = (1 + behind / 1.5) * 0.6
        else:
            glow = 0
        frame.append(add_white(c, glow * intensity) if glow else c)
    return frame


@animation("comet", 5)
def comet(start, end, rng):
    """A bright white comet (sometimes two) runs down the strip, leaving the
    new colors behind it."""
    n = len(start)
    pos = oriented(rng, n)
    tail = max(6, n / 8)
    two = rng.random() < 0.5
    lag = n / 4
    travel = n + tail + (lag if two else 0)

    def render(t):
        head = -2 + t * (travel + 2)
        frame = comet_frame(start, end, head, pos, tail)
        if two:
            frame = comet_frame(frame, frame, head - lag, pos, tail * 0.7, 0.6)
        return frame

    return [Phase(1, QuadEaseInOut, render)]


@animation("comet_passes", 8)
def comet_passes(start, end, rng):
    """A comet bounces back and forth three times.  Each pass moves the colors
    a third of the way from old to new."""
    n = len(start)
    passes = 3
    tail = max(5, n / 10)
    forward = oriented(rng, n)
    steps = [[mix(a, b, k / passes) for a, b in zip(start, end)] for k in range(passes + 1)]

    def make(k):
        pos = forward if k % 2 == 0 else (lambda i: n - 1 - forward(i))

        def render(t):
            head = -2 + t * (n + tail + 2)
            return comet_frame(steps[k], steps[k + 1], head, pos, tail)

        return Phase(1, SineEaseInOut, render)

    return [make(k) for k in range(passes)]


@animation("gravity_stack", 7)
def gravity_stack(start, end, rng):
    """The new colors drop in one pixel at a time from the far end and stack up
    from pixel 0, while the old colors dim behind them."""
    n = len(start)
    first_fall = 0.18  # share of the animation the first (longest) drop takes
    accel = 2 * n / first_fall**2
    fall = [math.sqrt(2 * (n - j) / accel) for j in range(n)]
    gap = (1 - fall[-1]) / max(n - 1, 1)
    launch = [j * gap for j in range(n)]
    land = [launch[j] + fall[j] for j in range(n)]

    def render(t):
        dim = 1 - 0.75 * smoothstep(t / 0.08)
        frame = [end[j] if t >= land[j] else scale(start[j], dim) for j in range(n)]
        for j in range(n):
            if launch[j] <= t < land[j]:
                dt = t - launch[j]
                y = n - 0.5 * accel * dt * dt
                lo = math.floor(y)
                frac = y - lo
                for p, k in ((lo, 1 - frac), (lo + 1, frac)):
                    if 0 <= p < n and t < land[p]:
                        frame[p] = mix(frame[p], end[j], k)
        return frame

    return [Phase(1, LinearInOut, render)]


@animation("noise_bloom", 7)
def noise_bloom(start, end, rng):
    """Pockets of the new colors bloom and spread like ink in water, following
    a slowly drifting noise pattern."""
    n = len(start)
    noise = noise_1d(rng, n, feature=max(4, n / 7))
    drift = 0.8
    soft = 0.08
    samples = [noise(i, d / 10 * drift) for d in range(11) for i in range(n)]
    low, high = min(samples), max(samples)
    spread = max(high - low, 1e-6)

    def render(t):
        threshold = t * (1 + 2 * soft) - soft
        frame = []
        for i in range(n):
            f = (noise(i, t * drift) - low) / spread
            b = smoothstep((threshold - f) / soft * 0.5 + 0.5)
            c = mix(start[i], end[i], b)
            frame.append(add_white(c, b * (1 - b) * 0.8))
        return frame

    return [Phase(1, SineEaseInOut, render)]


@animation("shockwave", 4)
def shockwave(start, end, rng):
    """A white pulse blasts out both ways from a random point, leaving the new
    colors behind it, with a fainter echo after it."""
    n = len(start)
    origin = rng.uniform(0, n - 1)
    reach = max(origin, n - 1 - origin)
    width = max(1.5, n / 50)
    echo = max(6, n / 12)
    dist = [abs(i - origin) for i in range(n)]

    def render(t):
        r = t * (reach + width * 3 + echo)
        fade = 1 - 0.4 * t
        frame = []
        for i in range(n):
            d = dist[i]
            c = mix(start[i], end[i], clamp01((r - d) / width))
            glow = math.exp(-(((d - r) / width) ** 2)) * fade
            if r > echo:
                glow += 0.35 * math.exp(-(((d - r + echo) / (width * 1.5)) ** 2)) * fade
            frame.append(add_white(c, min(glow, 1)))
        return frame

    return [Phase(1, QuadEaseOut, render)]


@animation("conveyor_push", 5)
def conveyor_push(start, end, rng):
    """The new colors slide in from one end and push the old ones off the
    other."""
    n = len(start)
    flip = rng.random() < 0.5
    pos = (lambda i: n - 1 - i) if flip else (lambda i: i)
    # In positions from the start end
    old = [start[pos(x)] for x in range(n)]
    new = [end[pos(x)] for x in range(n)]

    def get(k):
        return old[k] if k >= 0 else new[k + n]

    def render(t):
        shift = t * n
        frame = [None] * n
        for x in range(n):
            p = x - shift
            k = math.floor(p)
            frame[pos(x)] = mix(get(k), get(min(k + 1, n - 1)), p - k)
        return frame

    return [Phase(1, CubicEaseInOut, render)]


@animation("breathe_swap", 6)
def breathe_swap(start, end, rng):
    """The strip dims down (not to black), drifts to the new colors while dim,
    then brightens again.  Calm."""
    low = 0.3

    return [
        Phase(0.3, SineEaseInOut, lambda t: [scale(a, 1 - (1 - low) * t) for a in start]),
        Phase(
            0.4,
            SineEaseInOut,
            lambda t: [scale(mix_hsv(a, b, t), low) for a, b in zip(start, end)],
        ),
        Phase(0.3, SineEaseInOut, lambda t: [scale(b, low + (1 - low) * t) for b in end]),
    ]


# The animations the client picks from (seeded by the light set's id).  Every
# client must have the same list, in the same order, so they all pick the
# same animation for a set.  Keep it a constant, not config.
ANIMATIONS = [
    roll_out_in,
    fade_random,
    roll_around,
    sparkle_fade,
    close_open,
    hsv_drift,
    comet,
    comet_passes,
    gravity_stack,
    noise_bloom,
    shockwave,
    conveyor_push,
    breathe_swap,
]
