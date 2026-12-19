# Turn off the lights strip.  The client also turns the strip off when it is
# stopped; this is a fallback, e.g. after a crash.  Don't run it while the
# client is running: two processes driving the strip garble it.

# Dependencies
import logging

from config import get_config
from dotenv import load_dotenv
from utils import create_strip, strip_off

# Config
load_dotenv()
config = get_config()

# Logging
logging.basicConfig(level=config["log_level"])
logger = logging.getLogger("lumiere-client")
logger.info(config)


def main():
    """Turn every pixel off."""
    strip_off(create_strip(config), config["gamma_correction"])


if __name__ == "__main__":
    main()
