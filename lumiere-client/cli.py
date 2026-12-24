# Command line tools for trying animations, in the terminal or on the strip.
#
#   uv run lumiere-client/cli.py list
#   uv run lumiere-client/cli.py preview shockwave --speed 0.5 --loop
#   uv run lumiere-client/cli.py bench
#   sudo uv run lumiere-client/cli.py preview --strip comet   (on a Pi)
#
# The service is still started with client.py.
import colorsys
import random
import time

import click
from animate import ANIMATIONS, REGISTRY, frames, play
from frames import to_rgb


def parse_colors(value):
    """'red,#00ff00' -> ['#ff0000', '#00ff00'], checking each color."""
    if value is None:
        return None
    colors = [c.strip() for c in value.split(",") if c.strip()]
    if not colors:
        raise click.BadParameter("give at least one color")
    try:
        return [rgb_to_hex(to_rgb(c)) for c in colors]
    except ValueError as e:
        raise click.BadParameter(str(e))


def rgb_to_hex(rgb):
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


def random_colors(rng):
    """A few saturated colors, like a typical light set."""
    count = rng.randint(1, 4)
    return [
        rgb_to_hex(colorsys.hsv_to_rgb(rng.random(), rng.uniform(0.6, 1), 1))
        for _ in range(count)
    ]


def pick_animations(names):
    if not names:
        return list(ANIMATIONS)
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        raise click.BadParameter(
            f"unknown: {', '.join(unknown)}. Try `list`.", param_hint="NAMES"
        )
    return [REGISTRY[n] for n in names]


@click.group()
def cli():
    """Try Lumiere animations without the API."""


@cli.command("list")
def list_animations():
    """Show every animation; * marks the ones the client uses."""
    enabled = {a.name for a in ANIMATIONS}
    width = max(len(n) for n in REGISTRY)
    for name, anim in REGISTRY.items():
        mark = "*" if name in enabled else " "
        click.echo(f"{mark} {name:<{width}}  {anim.length:>4.1f}s  {anim.description}")


@cli.command()
@click.argument("names", nargs=-1)
@click.option("--from", "from_", help="Start colors, comma separated (names or hex).")
@click.option("--to", help="End colors, comma separated.")
@click.option("--seed", default=None, help="Seed for random colors (default: random).")
@click.option("--id", "set_id", default=None, help="Light set id, seeds the animation.")
@click.option("--pixels", default=100, show_default=True, help="Number of pixels.")
@click.option("--spread", default=1, show_default=True, help="Repeat each color this many times.")
@click.option("--fps", default=30, show_default=True)
@click.option("--speed", default=1.0, show_default=True, help="0.5 is half speed.")
@click.option("--loop", is_flag=True, help="Repeat until Ctrl-C.")
@click.option("--wide", is_flag=True, help="Two characters per pixel.")
@click.option("--hold", default=1.0, show_default=True, help="Seconds to show the colors before and after.")
@click.option("--strip", is_flag=True, help="Show on the real LEDs (Pi only, service stopped, sudo).")
def preview(names, from_, to, seed, set_id, pixels, spread, fps, speed, loop, wide, hold, strip):
    """Play animations (default: all the client uses) in the terminal."""
    animations = pick_animations(names)
    rng = random.Random(seed)
    output = make_output(strip, wide)
    if strip:
        pixels = output.strip.numPixels()

    def colors(given):
        return repeat(parse_colors(given) or random_colors(rng), pixels, spread)

    start_given, end_given = from_, to
    try:
        while True:
            for anim in animations:
                start = colors(start_given)
                end = colors(end_given)
                anim_id = set_id or f"{rng.random():.6f}"
                label = f"{anim.name} ({anim.length}s at {speed}x)  id={anim_id}"
                show_still(output, start, f"{label}  [start]", hold / speed)
                set_label(output, label)
                work = play(anim, start, end, anim_id, output, framerate=fps, speed=speed)
                show_still(output, end, f"{label}  [end, {len(work)} frames]", hold / speed)
                finish(output)
                # Chain sets when colors are random, like the real lights
                if not end_given and not start_given:
                    start_given = ",".join(dict.fromkeys(end))
            if not loop:
                break
    except KeyboardInterrupt:
        finish(output)


def repeat(colors, pixels, spread):
    return [colors[(i // spread) % len(colors)] for i in range(pixels)]


def make_output(strip, wide):
    if strip:
        from config import get_config
        from dotenv import load_dotenv
        from outputs import StripOutput
        from utils import create_strip

        load_dotenv()
        config = get_config()
        return StripOutput(create_strip(config), config["gamma_correction"])

    from outputs import TerminalOutput

    return TerminalOutput(wide=wide)


def set_label(output, label):
    if hasattr(output, "label"):
        output.label = label


def show_still(output, colors, label, seconds):
    set_label(output, label)
    output.show([to_rgb(c) for c in colors])
    time.sleep(seconds)


def finish(output):
    if hasattr(output, "finish"):
        output.finish()


@cli.command()
@click.argument("names", nargs=-1)
@click.option("--pixels", default=100, show_default=True)
@click.option("--fps", default=30, show_default=True)
@click.option("--runs", default=3, show_default=True, help="Ids to try per animation.")
def bench(names, pixels, fps, runs):
    """Time how long frames take to work out, against the frame budget.
    Run it on a Pi to check it keeps up."""
    budget = 1000 / fps
    rng = random.Random(1)
    click.echo(f"budget {budget:.1f} ms/frame at {fps} fps, {pixels} pixels")
    for anim in pick_animations(names):
        times = []
        for run in range(runs):
            start = repeat(random_colors(rng), pixels, 3)
            end = repeat(random_colors(rng), pixels, 3)
            it = frames(anim, start, end, f"bench-{run}", framerate=fps)
            while True:
                t0 = time.perf_counter()
                try:
                    next(it)
                except StopIteration:
                    break
                times.append((time.perf_counter() - t0) * 1000)
        avg = sum(times) / len(times)
        worst = max(times)
        flag = "  SLOW" if worst > budget * 0.5 else ""
        click.echo(f"{anim.name:<16} avg {avg:6.2f} ms  worst {worst:6.2f} ms{flag}")


@cli.command()
def off():
    """Turn every pixel off (Pi only, service stopped, sudo)."""
    from config import get_config
    from dotenv import load_dotenv
    from utils import create_strip, strip_off

    load_dotenv()
    config = get_config()
    strip_off(create_strip(config), config["gamma_correction"])


if __name__ == "__main__":
    cli()
