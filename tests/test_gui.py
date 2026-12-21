import os
import unittest
from time import monotonic

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtTest import QTest

from gui import STYLE, QApplication, Window


class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def test_run_export_and_close(self):
        w = Window()
        w.show()
        w.slider.setValue(0)
        w.workers.setCurrentIndex(0)
        w.rounds.setValue(1)
        w.repeats.setValue(1)
        w.go.click()
        self.assertFalse(w.once.isEnabled())
        deadline = monotonic() + 30
        while w.job and monotonic() < deadline:
            QTest.qWait(30)
        self.assertIsNone(w.job)
        self.assertEqual(w.table.rowCount(), 1)
        self.assertTrue(w.export.isEnabled())
        self.assertEqual(w.allocated.text(), "0 MiB")
        for i in range(3):
            w.metric.setCurrentIndex(i)
            w.chart.draw()
        w.once.click()
        w.close()
        while w.job and monotonic() < deadline:
            QTest.qWait(30)
        self.assertIsNone(w.job)
        self.assertFalse(w.isVisible())
