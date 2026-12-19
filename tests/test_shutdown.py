import threading
import time

import pytest

from utils import shutdown


class Exited(Exception):
    pass


def make_exit(lock, record):
    def fake_exit(code):
        record["code"] = code
        record["lock_held"] = lock.locked()
        raise Exited()

    return fake_exit


def no_sleep(seconds):
    pass


def test_shutdown_blanks_then_exits_holding_the_lock(strip):
    lock = threading.Lock()
    record = {}

    with pytest.raises(Exited):
        shutdown(strip, lock, 0, exit=make_exit(lock, record), sleep=no_sleep)

    assert strip.pixels == [0] * strip.numPixels()
    assert strip.shows == 1
    assert record == {"code": 0, "lock_held": True}


def test_shutdown_waits_for_a_running_animation(strip):
    lock = threading.Lock()
    record = {}
    shows_when_released = []
    lock.acquire()

    def animation_finishes():
        time.sleep(0.2)
        shows_when_released.append(strip.shows)
        lock.release()

    threading.Thread(target=animation_finishes).start()

    with pytest.raises(Exited):
        shutdown(strip, lock, 0, exit=make_exit(lock, record), sleep=no_sleep)

    # Nothing was sent before the animation let go of the lock
    assert shows_when_released == [0]
    assert strip.shows == 1


def test_shutdown_blanks_anyway_after_timeout(strip):
    lock = threading.Lock()
    lock.acquire()  # never released
    record = {}

    with pytest.raises(Exited):
        shutdown(
            strip, lock, 0, exit=make_exit(lock, record), timeout=0.1, sleep=no_sleep
        )

    assert strip.pixels == [0] * strip.numPixels()
    assert record["code"] == 0


def test_shutdown_without_a_strip_still_exits():
    lock = threading.Lock()
    record = {}

    with pytest.raises(Exited):
        shutdown(None, lock, 0, exit=make_exit(lock, record), sleep=no_sleep)

    assert record["code"] == 0
