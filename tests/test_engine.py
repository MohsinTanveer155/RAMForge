import unittest
from multiprocessing.shared_memory import SharedMemory
from threading import Event
from unittest.mock import patch

import numpy as np

from benchmark import Config, run
from hardware import counts, cpu_ids
from shared_engine import Cancelled, blocks, dataset, views
from workloads import layout, transform


class SharedEngineTests(unittest.TestCase):
    def test_exact_cover(self):
        for n in (1, 3, 101, 128, 10007):
            for p in (1, 2, 7, 16):
                chunks = blocks(n, p)
                self.assertEqual(
                    [j for a, b in chunks for j in range(a, b)], list(range(n))
                )
                lengths = [b - a for a, b in chunks]
                self.assertGreater(min(lengths), 0)
                self.assertLessEqual(max(lengths) - min(lengths), 1)

    def test_aliasing_and_release(self):
        with dataset("matrix", 8, 1, lambda: None) as (name, y):
            other = SharedMemory(name=name)
            try:
                src, dst = views(other, "matrix", 8)
                self.assertFalse(np.shares_memory(src, dst))
                dst[9, 7] = 42
                self.assertEqual(y[9, 7], 42)
            finally:
                other.close()
        with self.assertRaises(FileNotFoundError):
            SharedMemory(name=name)

    def test_exception_unlinks(self):
        with (
            self.assertRaisesRegex(ValueError, "injected"),
            dataset("matrix", 8, 1, lambda: None) as (name, _),
        ):
            raise ValueError("injected")
        with self.assertRaises(FileNotFoundError):
            SharedMemory(name=name)

    def test_cancel_after_workers_ready(self):
        stop = Event()

        def emit(kind, value):
            if kind == "progress":
                stop.set()

        with self.assertRaises(Cancelled):
            run(Config("matrix", 16, 1, 30, 2), emit=emit, stop=stop)
        self.assertEqual(len(run(Config("matrix", 8, 1, 1, 1))), 1)

    def test_budget_rejected_before_allocation(self):
        with (
            patch("shared_engine.budget", return_value=10),
            self.assertRaises(ValueError),
        ):
            run(Config("matrix", 11, 1))

    def test_cpu_options(self):
        self.assertEqual(counts(17), [1, 2, 4, 8, 16, 17])
        with self.assertRaises(ValueError):
            run(Config(workers=len(cpu_ids()) + 1))

    def test_frame_count(self):
        self.assertEqual(layout("images", 2048)[0], (517, 1080, 1920))

    def test_gamma_reference(self):
        raw = np.arange(256, dtype=np.uint8).reshape(1, 16, 16)
        out = np.empty_like(raw)
        transform(raw, out, "images", 3)
        expected = np.rint(255 * (raw.astype(float) / 255) ** (0.94**3))
        np.testing.assert_allclose(out, expected, atol=1, rtol=0)
