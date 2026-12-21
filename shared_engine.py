"""A parent-owned shared segment with two non-overlapping ndarray views."""

import os
from contextlib import contextmanager
from multiprocessing import TimeoutError as PoolTimeout
from multiprocessing import get_context, shared_memory, util
from queue import Empty
from time import perf_counter

import numpy as np

from hardware import MIB, budget
from workloads import initialize, layout, transform


class Cancelled(Exception):
    pass


def blocks(rows, workers):
    """Balance row counts to within one row and allow dynamic scheduling."""
    n = min(rows, workers * 16)
    return [(i * rows // n, (i + 1) * rows // n) for i in range(n)]


def views(segment, mode, mib):
    shape, dtype = layout(mode, mib)
    source = np.ndarray(shape, dtype=dtype, buffer=segment.buf)
    output = np.ndarray(shape, dtype=dtype, buffer=segment.buf, offset=source.nbytes)
    return source, output


@contextmanager
def dataset(mode, mib, workers, check):
    cap = budget(workers)
    if not 8 <= mib <= cap:
        raise ValueError(
            f"Requested {mib} MiB. Current allocation range is 8–{cap} MiB."
        )
    segment = shared_memory.SharedMemory(create=True, size=mib * MIB)
    try:
        source, output = views(segment, mode, mib)
        initialize(source, mode, check)
        source.flags.writeable = False
        for start in range(0, len(output), 4 if mode == "images" else 4096):
            check()
            output[start : start + (4 if mode == "images" else 4096)].fill(0)
        yield segment.name, output
    finally:
        try:
            segment.close()
        finally:
            segment.unlink()


def _attach(name, mode, mib, rounds, counter, ready):
    global _segment, _source, _output, _mode, _rounds, _counter
    try:
        _segment = shared_memory.SharedMemory(name=name)
        util.Finalize(None, _segment.close, exitpriority=10)
        _source, _output = views(_segment, mode, mib)
        _source.flags.writeable = False
        _mode, _rounds, _counter = mode, rounds, counter
        transform(_source[:1], np.empty_like(_source[:1]), mode, 1)
        ready.put(None)
    except Exception as exc:  # noqa: BLE001 - relay unexpected errors to the GUI
        ready.put(str(exc) or type(exc).__name__)


def _compute(bounds):
    start, stop = bounds
    transform(_source[start:stop], _output[start:stop], _mode, _rounds)
    with _counter.get_lock():
        _counter.value += stop - start
    return os.getpid()


def timed_pass(name, mode, mib, rounds, rows, workers, repeats, check, tick):
    """Warm all processes before timing. Keep the same pool for repetitions."""
    ctx = get_context("spawn")
    counter, ready = ctx.Value("q", 0), ctx.Queue()
    tasks = blocks(rows, workers)
    times, pids = [], set()
    pool = None
    try:
        pool = ctx.Pool(
            workers,
            initializer=_attach,
            initargs=(name, mode, mib, rounds, counter, ready),
        )
        deadline = perf_counter() + 90
        for _ in range(workers):
            while True:
                check()
                try:
                    error = ready.get(timeout=0.1)
                    if error:
                        raise RuntimeError(error)
                    break
                except Empty:
                    if perf_counter() > deadline:
                        raise TimeoutError("Pool startup took over 90 seconds.")
        for trial in range(repeats):
            check()
            counter.value = 0
            tick(trial, 0)
            begin = perf_counter()
            result = pool.map_async(_compute, tasks, chunksize=1)
            last, changed = 0, begin
            while not result.ready():
                check()
                try:
                    ids = result.get(timeout=0.07)
                    break
                except PoolTimeout:
                    done = counter.value
                    if done != last:
                        last, changed = done, perf_counter()
                        tick(trial, done)
                    if perf_counter() - changed > 300:
                        raise TimeoutError("No chunk finished for five minutes.")
            else:
                ids = result.get()
            times.append(perf_counter() - begin)
            if counter.value != rows:
                raise RuntimeError("Incomplete output")
            pids.update(ids)
            tick(trial, rows)
        pool.close()
        return times, len(pids)
    except BaseException:
        if pool is not None:
            pool.terminate()
        raise
    finally:
        if pool is not None:
            pool.join()
        ready.close()
        ready.join_thread()
