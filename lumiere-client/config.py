import logging
from os import environ

from utils import STRIP_TYPES


def get_config():
    """Simple function to get values from environment variables and provide defaults"""

    # Strip color order, mapped to rpi_ws281x constants in create_strip
    strip_type = environ.get("STRIP_TYPE", "rgb").lower()
    strip_type = strip_type if strip_type in STRIP_TYPES else "rgb"

    return {
        "api_domain": environ.get("API_DOMAIN", "https://api.lumiere.lighting"),
        "pixel_length": int(environ.get("PIXEL_LENGTH", 100)),
        "dma_channel": int(environ.get("DMA_CHANNEL", 10)),
        "gpio_channel": int(environ.get("GPIO_CHANNEL", 18)),
        "brightness": int(environ.get("BRIGHTNESS", 255)),
        "strip_type": strip_type,
        "max_spread": int(environ.get("MAX_SPREAD", 5)),
        "log_level": int(environ.get("LOG_LEVEL", logging.WARNING)),
        "frame_rate": int(environ.get("FRAME_RATE", 30)),
        "gamma_correction": float(environ.get("GAMMA_CORRECTION", "2.3")),
        "refresh_interval": float(environ.get("REFRESH_INTERVAL", 5)),
    }
