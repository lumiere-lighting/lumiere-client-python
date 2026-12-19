import math
import os
import random
import time

from coloraide import Color

# Strip color orders, mapped to rpi_ws281x constants in create_strip
STRIP_TYPES = ("rgb", "rbg", "grb", "gbr", "brg", "bgr")

# Seconds to wait after the last show() so the DMA transfer finishes before
# the process exits
SHOW_SETTLE_SECONDS = 0.05


# Pack 0 - 255 channel values into a 24 bit pixel color, the same as
# rpi_ws281x.Color (which we don't import so this is testable off a Pi).
def pack_color(red, green, blue):
    return (red << 16) | (green << 8) | blue


# Channel value (0 - 1) to a byte (0 - 255).  Clamped so an out of range
# value can't spill into another channel of the packed pixel color.
def channel_to_byte(value, gamma_correction):
    value = min(max(value, 0.0), 1.0)
    return min(max(math.ceil(gamma_correct(value, gamma_correction) * 255), 0), 255)


# Coloraide color to pixel
def color_to_pixel(color, gamma_correction):
    return pack_color(
        channel_to_byte(color.get("srgb.red"), gamma_correction),
        channel_to_byte(color.get("srgb.green"), gamma_correction),
        channel_to_byte(color.get("srgb.blue"), gamma_correction),
    )


# Hex to pixel
def hex_to_pixel(hex_string, gamma_correction):
    return color_to_pixel(Color(hex_string), gamma_correction)


# Spread out colors into strip
def spread_colors(colors, pixel_length, id, max_spread):
    random.seed(f"{id}-spread")
    spread = random.randint(1, max_spread)
    full_colors = []

    # Fill in colors.  Probably a more efficient way to do this.
    spread_place = 0
    color_place = 0
    for i in range(pixel_length):
        full_colors.append(colors[color_place])

        # Spread place used to know how many times to repeat the color place
        spread_place = 0 if spread_place == spread - 1 else spread_place + 1

        # When the spread place starts, increment the color.
        if i > 0 or spread == 1:
            color_place = color_place + 1 if spread_place == 0 else color_place
            color_place = 0 if color_place >= len(colors) else color_place

    return full_colors


# Set all colors in a strip
def strip_set_colors(strip, colors, gamma_correction):
    for i in range(len(colors)):
        if isinstance(colors[i], Color):
            strip.setPixelColor(i, color_to_pixel(colors[i], gamma_correction))
        else:
            strip.setPixelColor(i, hex_to_pixel(colors[i], gamma_correction))


# Correct gamma for a value.  Value should be value between 0 and 1.
# Inspiration:
# https://github.com/adafruit/Adafruit_CircuitPython_FancyLED/blob/main/adafruit_fancyled/adafruit_fancyled.py#L372
def gamma_correct(value, gamma_correction):
    if not gamma_correction:
        return value

    return pow(value, gamma_correction)


# Create and start the LED strip.  rpi_ws281x is imported here, not at the
# top, so the rest of the code can be imported and tested off a Raspberry Pi.
def create_strip(config):
    from rpi_ws281x import PixelStrip, ws

    strip_type = getattr(ws, f"WS2811_STRIP_{config['strip_type'].upper()}")
    strip = PixelStrip(
        config["pixel_length"],
        config["gpio_channel"],
        dma=config["dma_channel"],
        brightness=config["brightness"],
        strip_type=strip_type,
        freq_hz=800000,
        invert=False,
        channel=0,
        gamma=None,
    )
    strip.begin()
    return strip


# Turn every pixel off and wait for the transfer to finish
def strip_off(strip, gamma_correction, sleep=time.sleep):
    strip_set_colors(
        strip, [Color("black") for i in range(strip.numPixels())], gamma_correction
    )
    strip.show()
    sleep(SHOW_SETTLE_SECONDS)


# Turn the strip off and exit, for when the service is stopped.  Waits up to
# timeout seconds for the lock (e.g. a running animation), but blanks anyway
# after that.  The lock is never released, so nothing can write to the strip
# between blanking and exiting.
def shutdown(strip, lock, gamma_correction, exit=os._exit, timeout=8, sleep=time.sleep):
    lock.acquire(timeout=timeout)
    if strip is not None:
        strip_off(strip, gamma_correction, sleep=sleep)
    exit(0)
