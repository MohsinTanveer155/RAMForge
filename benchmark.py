"""Common benchmark controller for the command line and Qt dashboard."""

import csv
import hashlib
from dataclasses import asdict, dataclass
from statistics import median
from time import perf_counter

import numpy as np

from hardware import counts, cpu_ids
from shared_engine import Cancelled, dataset, timed_pass
from workloads import MODES


@dataclass(frozen=True)
class Config:
    mode: str = "matrix"
    mib: int = 128
    workers: int = 4
    rounds: int = 12
    repeats: int = 3


@dataclass(frozen=True)
class Result:
    mode: str
    mib: int
    rounds: int
    rows: int
    workers: int
    active_pids: int
    seconds: float
    speedup: float | None
    efficiency_pct: float | None
    samples_s: str
    checksum: str


def export_csv(path, rows):
    if not rows:
        raise ValueError("Run a benchmark first.")
    with open(path, "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(asdict(rows[0])))
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)


def run(config, sweep=True, emit=lambda kind, data: None, stop=None, save=None):
    """All emitted events are small metadata. No shared view escapes this function."""
    c = config
    if c.mode not in MODES or not 1 <= c.workers <= len(cpu_ids()):
        raise ValueError("Invalid workload or CPU count.")
    if not (1 <= c.rounds <= 100 and 1 <= c.repeats <= 10):
        raise ValueError("Use 1–100 iterations and 1–10 trials.")

    def check():
        if stop is not None and stop.is_set():
            raise Cancelled()

    check()
    points = counts(c.workers) if sweep else [c.workers]
    repeats = c.repeats if sweep else 1
    results = []
    baseline = None
    start = perf_counter()
    emit("status", "Preparing shared memory")
    with dataset(c.mode, c.mib, c.workers, check) as (name, output):
        emit("allocated", c.mib)
        for i, p in enumerate(points):
            check()
            emit("status", f"Starting {p} worker{'s' if p != 1 else ''}")

            def tick(trial, done, i=i, p=p):
                fraction = (i + (trial + done / len(output)) / repeats) / len(points)
                emit("progress", (fraction, p, trial + 1, repeats, done, len(output)))

            times, active = timed_pass(
                name, c.mode, c.mib, c.rounds, len(output), p, repeats, check, tick
            )
            check()
            emit("status", f"Checking output from {p} worker{'s' if p != 1 else ''}")
            digest = hashlib.blake2b(digest_size=16)
            view = memoryview(output).cast("B")
            try:
                for offset in range(0, len(view), 8 * 1024**2):
                    check()
                    digest.update(view[offset : offset + 8 * 1024**2])
            finally:
                view.release()
            checksum = digest.hexdigest()
            if results and checksum != results[0].checksum:
                raise RuntimeError("Output differs from the single-process reference.")
            seconds = median(times)
            if p == 1:
                baseline = seconds
            speed = baseline / seconds if baseline else None
            row = Result(
                c.mode,
                c.mib,
                c.rounds,
                len(output),
                p,
                active,
                seconds,
                speed,
                100 * speed / p if speed else None,
                "|".join(f"{t:.9f}" for t in times),
                checksum,
            )
            results.append(row)
            emit("result", row)
        check()
        if save:
            emit("status", "Saving output array")
            np.save(save, output, allow_pickle=False)
    emit("allocated", 0)
    emit("finished", perf_counter() - start)
    return results
