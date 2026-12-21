"""Resource discovery. All user-facing allocation sizes are binary units."""

import os
import shutil
import sys
from pathlib import Path

import psutil

MIB = 1024**2


def cpu_ids():
    try:
        return sorted(psutil.Process().cpu_affinity()) or [0]
    except (AttributeError, psutil.Error, OSError):
        return list(range(os.cpu_count() or 1))


def counts(limit):
    """Powers of two and the exact requested endpoint."""
    if limit < 1:
        raise ValueError("Select at least one process.")
    return sorted({1 << i for i in range(limit.bit_length())} | {limit})


def budget(workers):
    """Conservative preflight estimate, never a guarantee against other processes."""
    free = psutil.virtual_memory().available
    if sys.platform.startswith("linux"):
        root = Path("/sys/fs/cgroup")
        try:
            cap = int((root / "memory.max").read_text())
            free = min(free, cap - int((root / "memory.current").read_text()))
        except (ValueError, OSError):
            pass
    usable = min(int(free * 0.80), free - (512 + 64 * workers) * MIB)
    if sys.platform.startswith("linux") and os.path.isdir("/dev/shm"):
        usable = min(usable, int(shutil.disk_usage("/dev/shm").free * 0.90))
    return max(0, usable // MIB)


def sizes(workers):
    cap = budget(workers)
    choices = [8, 16, 32, 64, 128, 256, 512, 768]
    choices.extend(range(1024, cap + 1, 1024))
    return [n for n in choices if n <= cap]


def size_label(mib):
    return f"{mib / 1024:g} GiB" if mib >= 1024 else f"{mib:g} MiB"
