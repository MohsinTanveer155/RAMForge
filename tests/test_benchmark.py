import csv
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmark import Config, export_csv, run
from hardware import cpu_ids
from workloads import DATA


class BenchmarkTests(unittest.TestCase):
    def test_parallel_output_metrics_export(self):
        p = min(2, len(cpu_ids()))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            events = []
            rows = run(
                Config("matrix", 8, p, 2, 2),
                emit=lambda k, v: events.append((k, v)),
                save=path / "y.npy",
            )
            self.assertEqual(len(rows), p)
            self.assertEqual(len({r.checksum for r in rows}), 1)
            for r in rows:
                self.assertAlmostEqual(r.speedup, rows[0].seconds / r.seconds)
                self.assertAlmostEqual(r.efficiency_pct, 100 * r.speedup / r.workers)
                self.assertEqual(len(r.samples_s.split("|")), 2)
            progress = [v[0] for k, v in events if k == "progress"]
            self.assertEqual(progress, sorted(progress))
            self.assertEqual(progress[-1], 1)
            x = np.load(DATA / "features.npy")
            expected = np.sin(2.75 * (np.sin(2.75 * x) + 0.15)) + 0.15
            np.testing.assert_allclose(
                np.load(path / "y.npy")[: len(x)], expected, atol=1e-6
            )
            export_csv(path / "results.csv", rows)
            with (path / "results.csv").open() as stream:
                self.assertEqual(
                    list(csv.DictReader(stream))[-1]["checksum"], rows[-1].checksum
                )

    def test_parallel_images(self):
        p = min(2, len(cpu_ids()))
        rows = run(Config("images", 8, p, 2, 1))
        self.assertEqual(rows[0].checksum, rows[-1].checksum)

    @unittest.skipUnless(len(cpu_ids()) >= 2, "Requires two logical CPUs")
    def test_single_run_does_not_invent_baseline(self):
        row = run(Config("matrix", 8, 2, 1, 3), sweep=False)[0]
        self.assertIsNone(row.speedup)
        self.assertIsNone(row.efficiency_pct)
        self.assertNotIn("|", row.samples_s)
