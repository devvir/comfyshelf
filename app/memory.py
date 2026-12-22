"""The server's memory given back to the system. glibc keeps what a thread freed for that thread's next use: with a
connection's cache and a list of a hundred thousand jobs per request thread, a server that was busy once held
hundreds of megabytes for ever. Told to return freed memory sooner, it holds what it uses."""
from __future__ import annotations

import ctypes
import logging

log = logging.getLogger(__name__)
M_TRIM_THRESHOLD, M_MMAP_THRESHOLD = -1, -3  # glibc's mallopt parameters (malloc.h)


def frugal() -> bool:
    """Freed memory goes back to the system past 1 MB at the top of the heap, and a block of 64 kB or more is the
    system's own (returned whole when freed). True when the C library took both (glibc; another one is left as it is)."""
    try:
        libc = ctypes.CDLL("libc.so.6")
        return bool(libc.mallopt(M_TRIM_THRESHOLD, 1 << 20) and libc.mallopt(M_MMAP_THRESHOLD, 64 << 10))
    except (OSError, AttributeError):
        return False
