# Dependencies
import logging
import random
import signal
import threading
import time

import socketio
from animate import all_animations
from config import get_config
from dotenv import load_dotenv
from tenacity import after_log, retry, stop_after_attempt, wait_fixed
from utils import create_strip, shutdown, spread_colors, strip_set_colors

# Config
load_dotenv()
config = get_config()

# Logging
logging.basicConfig(level=config["log_level"])
logger = logging.getLogger("lumiere-client")
logger.info(config)

# SocketIO client
sio = socketio.Client()

# Keep track of lights set
previous_lights = None
previous_spread = None

# Global strip
pixel_strip = None

# Guards writes to the strip so the refresher never sends mid-animation
strip_lock = threading.Lock()
refresher_started = False


# Socket on connection
@sio.event
def connect():
    logger.info("connection established")

    # Get lights on connection
    sio.emit("lights:get")


# Socket lights event
@sio.event
def lights(lights):
    logger.info(f"Lights: {lights}")
    global pixel_strip

    # Don't update if the same lights
    global previous_lights
    global previous_spread
    if (
        previous_lights is not None
        and "id" in previous_lights
        and lights["id"] == previous_lights["id"]
    ):
        id = lights["id"]
        logger.info(f"Same lights {id}, no update.")
        return

    # Spread out
    spread = spread_colors(
        lights["colors"], config["pixel_length"], lights["id"], config["max_spread"]
    )

    with strip_lock:
        # Animate if we know previous lights
        if previous_spread:
            id = lights["id"]
            random.seed(f"{id}-animation")
            animation = random.choice(all_animations)
            animation(
                previous_spread,
                spread,
                pixel_strip,
                lights["id"],
                framerate=config["frame_rate"],
                gamma_correction=config["gamma_correction"],
            )

        # Always end on the exact final colors, which also re-sends them in
        # case the last animation frame was corrupted.
        strip_set_colors(pixel_strip, spread, config["gamma_correction"])
        pixel_strip.show()

    # Keep track of lights
    previous_lights = lights
    previous_spread = spread


# Socket disconnect
@sio.event
def disconnect():
    logger.info("disconnected from server")


def refresh_strip():
    """Periodically re-send the current colors so a corrupted frame heals."""
    while True:
        time.sleep(config["refresh_interval"])
        with strip_lock:
            if pixel_strip is not None:
                pixel_strip.show()


def handle_stop(signum, frame):
    """Blank the strip and exit when stopped (e.g. `service lumiere-client stop`)."""
    logger.info(f"Signal {signum}, turning off the strip and exiting")
    shutdown(pixel_strip, strip_lock, config["gamma_correction"])


@retry(
    stop=stop_after_attempt(10),
    wait=wait_fixed(5),
    after=after_log(logger, logging.DEBUG),
)
def main():
    """Main program logic."""
    global pixel_strip

    pixel_strip = create_strip(config)

    # On a retry the new strip's buffer is black; restore the last colors so
    # the refresher doesn't blank the lights.
    if previous_spread:
        strip_set_colors(pixel_strip, previous_spread, config["gamma_correction"])

    # Turn the strip off when the service is stopped
    signal.signal(signal.SIGTERM, handle_stop)
    signal.signal(signal.SIGINT, handle_stop)

    # Start the refresher once, even if main() is retried
    global refresher_started
    if config["refresh_interval"] > 0 and not refresher_started:
        threading.Thread(target=refresh_strip, daemon=True).start()
        refresher_started = True

    # Connect to server
    sio.connect(config["api_domain"])
    sio.wait()


if __name__ == "__main__":
    main()
