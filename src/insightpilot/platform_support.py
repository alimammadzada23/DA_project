"""The few operating-system features the app uses, with safe fallbacks.

The same code runs on macOS and Linux, on Windows (no `fcntl`), and inside a browser tab
(Pyodide: one thread, no file locks, an in-memory disk).
"""
from contextlib import contextmanager
import sys
import threading

try:
    import fcntl
except ImportError:
    fcntl = None

IN_BROWSER = sys.platform == 'emscripten'
BROWSER_MEMORY = '1GB'       # a browser tab has at most 4 GB for Python, pandas and DuckDB together


@contextmanager
def file_lock(stream):
    """An exclusive lock on an open file. A browser tab is a single process, so it needs none."""
    if IN_BROWSER:
        yield
    elif fcntl is not None:
        fcntl.flock(stream, fcntl.LOCK_EX)
        try: yield
        finally: fcntl.flock(stream, fcntl.LOCK_UN)
    else:
        import msvcrt
        stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        try: yield
        finally: stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


@contextmanager
def interrupt_after(seconds, connection):
    """Interrupt a running query after `seconds`. Browsers cannot start a timer thread, so there it only yields."""
    if IN_BROWSER:
        yield; return
    timer = threading.Timer(seconds, connection.interrupt); timer.start()
    try: yield
    finally: timer.cancel(); timer.join()
