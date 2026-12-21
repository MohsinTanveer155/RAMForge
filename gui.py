"""RAMForge desktop. Only Qt's main thread touches widgets."""

from threading import Event
from time import perf_counter

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from benchmark import Config, export_csv, run
from dashboard import BLUE, DIM, MINT, Chart, Logo, Trend
from hardware import counts, size_label, sizes
from shared_engine import Cancelled
from telemetry import Telemetry
from workloads import MODES, layout

STYLE = """
QWidget { color:#edf3ff; font-size:14px; }
QMainWindow, QWidget#base, QScrollArea { background:#0b121e; border:none; }
QFrame#panel { background:#141e2d; border:1px solid #253247; border-radius:15px; }
QLabel { background:transparent; border:none; }
QPushButton,QComboBox,QSpinBox { background:#1c2a3e; border:1px solid #33445d;
    padding:7px 10px; border-radius:7px; min-height:19px; }
QPushButton { font-weight:600; }
QPushButton:hover,QComboBox:hover,QSpinBox:hover { border-color:#64cfbf; }
QPushButton#go { background:#47e1ba; color:#072d28; border-color:#47e1ba; }
QPushButton#go:hover { background:#75f4d4; }
QPushButton:disabled,QPushButton#go:disabled { color:#8394ac; background:#1b2839; border-color:#2c3a4d; }
QComboBox QAbstractItemView { background:#1c2a3e; selection-background-color:#315477; }
QProgressBar { background:#29384c; border:none; border-radius:3px; }
QProgressBar::chunk { background:#47e1ba; border-radius:3px; }
QSlider::groove:horizontal { background:#304157; height:5px; border-radius:2px; }
QSlider::sub-page:horizontal { background:#47e1ba; border-radius:2px; }
QSlider::handle:horizontal { background:#6eefd0; width:16px; margin:-6px 0; border-radius:8px; }
QTableWidget { background:transparent; border:none; gridline-color:#263447; }
QHeaderView::section { background:#1b283b; color:#afbdd2; border:none; padding:6px 0; font-size:12px; }
QScrollBar:vertical { background:#142031; width:8px; }
QScrollBar::handle:vertical { background:#435570; min-height:24px; border-radius:4px; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
QMessageBox { background:#141e2d; }
"""


def label(text, size=14, color=DIM, weight=400):
    widget = QLabel(text)
    widget.setStyleSheet(f"font-size:{size}px;color:{color};font-weight:{weight}")
    return widget


def row(*items):
    line = QHBoxLayout()
    line.setSpacing(10)
    for item in items:
        if item is None:
            line.addStretch()
        else:
            line.addWidget(item)
    return line


def panel():
    frame = QFrame()
    frame.setObjectName("panel")
    col = QVBoxLayout(frame)
    col.setContentsMargins(19, 17, 19, 17)
    col.setSpacing(12)
    return frame, col


def heading(text):
    return label(text, 17, "#f4f7ff", 600)


def bar(height=7):
    widget = QProgressBar()
    widget.setRange(0, 1000)
    widget.setFixedHeight(height)
    widget.setTextVisible(False)
    widget.setValue(0)
    return widget


class Job(QThread):
    message = pyqtSignal(str, object)

    def __init__(self, config, sweep):
        super().__init__()
        self.config, self.sweep = config, sweep
        self.stop = Event()

    def run(self):
        try:
            run(self.config, self.sweep, self.message.emit, self.stop)
        except Cancelled:
            self.message.emit("cancelled", None)
        except Exception as exc:  # noqa: BLE001 - relay unexpected errors to the GUI
            self.message.emit("failure", str(exc) or type(exc).__name__)


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RAMForge  •  Parallel processing")
        self.resize(1280, 870)
        self.setMinimumSize(820, 560)
        self.system = Telemetry()
        self.results = []
        self.job = None
        self.closing = False
        self.elapsed = 0
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        self.setCentralWidget(scroller)
        body = QWidget()
        body.setObjectName("base")
        body.setMinimumSize(1120, 790)
        scroller.setWidget(body)
        container = QVBoxLayout(body)
        container.setContentsMargins(24, 19, 24, 20)
        container.setSpacing(16)
        self.state = label("●   Ready", 14, MINT, 600)
        container.addLayout(
            row(
                Logo(),
                label("RAMForge", 26, "#f4f8ff", 700),
                label("   /   Parallel processing", 15),
                None,
                self.state,
            )
        )
        grid = QGridLayout()
        grid.setSpacing(15)
        container.addLayout(grid, 1)
        grid.addWidget(self.controls(), 0, 0, 2, 1)
        grid.addWidget(self.graph(), 0, 1)
        grid.addWidget(self.table_panel(), 1, 1)
        grid.addWidget(self.resources(), 0, 2, 2, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 3)
        grid.setRowStretch(1, 2)
        container.addWidget(self.footer())
        self.refresh_sizes()
        self.update_live()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_live)
        self.timer.start(500)

    def controls(self):
        frame, col = panel()
        frame.setFixedWidth(270)
        col.addWidget(heading("Run settings"))
        col.addSpacing(4)
        self.mode = QComboBox()
        for key, name in MODES.items():
            self.mode.addItem(name, key)
        self.workers = QComboBox()
        for n in counts(len(self.system.ids)):
            self.workers.addItem(f"{n} process{'es' if n != 1 else ''}", n)
        self.workers.setCurrentIndex(
            self.workers.findData(min(8, len(self.system.ids)))
        )
        for title, field in [("Workload", self.mode), ("Logical CPUs", self.workers)]:
            col.addWidget(label(title, 13))
            col.addWidget(field)
        self.amount = label("", 15, MINT, 600)
        col.addLayout(row(label("Shared RAM", 13), None, self.amount))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setMinimumHeight(22)
        self.slider.setPageStep(1)
        col.addWidget(self.slider)
        self.limit = label("", 12)
        col.addLayout(row(label("8 MiB", 12), None, self.limit))
        self.shape = label("", 13, "#c5d5ec")
        col.addWidget(self.shape)
        self.rounds = QSpinBox()
        self.rounds.setRange(1, 100)
        self.rounds.setValue(24)
        self.repeats = QSpinBox()
        self.repeats.setRange(1, 10)
        self.repeats.setValue(3)
        col.addLayout(row(label("Iterations", 13), None, self.rounds))
        col.addLayout(row(label("Trials per count", 13), None, self.repeats))
        self.sequence = label("", 12, BLUE)
        self.sequence.setWordWrap(True)
        col.addWidget(self.sequence)
        col.addStretch()
        self.go = QPushButton("Run benchmark")
        self.go.setObjectName("go")
        self.once = QPushButton("Run once")
        for button in (self.go, self.once):
            button.setMinimumHeight(40)
            col.addWidget(button)
        self.go.clicked.connect(lambda: self.start(True))
        self.once.clicked.connect(lambda: self.start(False))
        self.workers.currentIndexChanged.connect(self.refresh_sizes)
        self.slider.valueChanged.connect(self.describe)
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.options = [self.workers, self.mode, self.slider, self.rounds, self.repeats]
        return frame

    def change_mode(self):
        self.rounds.setValue(3 if self.mode.currentData() == "images" else 24)
        self.describe()

    def refresh_sizes(self):
        p = self.workers.currentData()
        previous = self.mib if hasattr(self, "mib") else 128
        self.choices = sizes(p)
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(len(self.choices) - 1, 0))
        if self.choices:
            self.slider.setValue(
                min(
                    range(len(self.choices)),
                    key=lambda i: abs(self.choices[i] - previous),
                )
            )
        self.slider.blockSignals(False)
        self.limit.setText(
            size_label(self.choices[-1]) if self.choices else "Unavailable"
        )
        self.sequence.setText("Benchmark  ·  " + " → ".join(map(str, counts(p))))
        for btn in (self.go, self.once, self.slider):
            btn.setEnabled(bool(self.choices))
        self.describe()

    def describe(self):
        if not self.choices:
            self.mib = 0
            self.amount.setText("—")
            self.shape.setText("Insufficient free memory")
            return
        self.mib = self.choices[self.slider.value()]
        self.amount.setText(size_label(self.mib))
        mode = self.mode.currentData()
        shape, _ = layout(mode, self.mib)
        self.shape.setText(
            f"{shape[0]:,} rows × 1,024 features"
            if mode == "matrix"
            else f"{shape[0]:,} frames · 1920 × 1080"
        )

    def graph(self):
        frame, col = panel()
        self.metric = QComboBox()
        self.metric.addItems(["Execution time", "Speedup", "Efficiency"])
        col.addLayout(row(heading("Scaling curve"), None, self.metric))
        self.chart = Chart()
        self.chart.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        col.addWidget(self.chart, 1)
        self.metric.currentIndexChanged.connect(self.redraw)
        self.redraw()
        return frame

    def redraw(self):
        self.chart.render_rows(self.results, self.metric.currentIndex())

    def table_panel(self):
        frame, col = panel()
        self.export = QPushButton("Export CSV")
        self.export.clicked.connect(self.export_results)
        self.export.setEnabled(False)
        self.summary = label("No runs yet", 12)
        col.addLayout(row(heading("Results"), None, self.export))
        col.addWidget(self.summary)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Workers", "Time", "Speedup", "Efficiency"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.setShowGrid(False)
        self.table.setMinimumHeight(120)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        col.addWidget(self.table, 1)
        return frame

    def resources(self):
        frame, col = panel()
        frame.setFixedWidth(276)
        col.addLayout(
            row(heading("System load"), None, label("●  LIVE", 11, MINT, 600))
        )
        self.cpu = label("", 21, MINT, 600)
        self.ram = label("", 21, BLUE, 600)
        self.ram_text = label("", 12)
        self.allocated = label("0 MiB", 13, "#e4ebff", 600)
        self.ct = Trend(self.system.cpu, MINT)
        self.rt = Trend(self.system.ram, BLUE)
        col.addLayout(row(label("CPU average"), None, self.cpu))
        col.addWidget(self.ct)
        col.addLayout(row(label("System RAM"), None, self.ram))
        col.addWidget(self.rt)
        col.addWidget(self.ram_text)
        col.addLayout(row(label("Shared buffer", 13), None, self.allocated))
        col.addSpacing(5)
        col.addLayout(
            row(
                heading("Logical CPUs"),
                None,
                label(str(len(self.system.ids)), 15, MINT, 600),
            )
        )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background:transparent;border:none")
        box = QWidget()
        lanes = QVBoxLayout(box)
        lanes.setContentsMargins(0, 0, 5, 0)
        lanes.setSpacing(9)
        self.lanes = []
        for i in self.system.ids:
            value = label("0%", 12, "#c4d3e9")
            value.setFixedWidth(43)
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            gauge = bar()
            lanes.addLayout(row(label(f"CPU {i:02}", 12), gauge, value))
            self.lanes.append((gauge, value))
        lanes.addStretch()
        scroll.setWidget(box)
        col.addWidget(scroll, 1)
        return frame

    def footer(self):
        frame, col = panel()
        self.detail = label("Choose a workload and start a run.", 14, "#d8e6fa", 500)
        self.clock = label("0.0 s", 14)
        self.clock.setMinimumWidth(96)
        self.clock.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.cancel = QPushButton("Cancel")
        self.cancel.setEnabled(False)
        self.cancel.clicked.connect(self.abort)
        self.progress = bar(8)
        self.percent = label("0%", 14, MINT, 600)
        col.addLayout(row(self.detail, None, self.clock, self.cancel))
        col.addLayout(row(self.progress, self.percent))
        return frame

    def update_live(self):
        loads, mem = self.system.sample()
        self.cpu.setText(f"{self.system.cpu[-1]:.0f}%")
        self.ram.setText(f"{mem.percent:.1f}%")
        self.ram_text.setText(
            f"{(mem.total - mem.available) / 2**30:.2f} of {mem.total / 2**30:.2f} GiB in use"
        )
        for (gauge, value), load in zip(self.lanes, loads):
            gauge.setValue(round(load * 10))
            value.setText(f"{load:.0f}%")
        self.ct.update()
        self.rt.update()
        if self.job:
            self.clock.setText(f"{perf_counter() - self.started:.1f} s")

    def start(self, sweep):
        if self.job:
            return
        c = Config(
            self.mode.currentData(),
            self.mib,
            self.workers.currentData(),
            self.rounds.value(),
            self.repeats.value(),
        )
        self.results.clear()
        self.table.setRowCount(0)
        self.metric.setCurrentIndex(0)
        self.redraw()
        self.state.setText("●   Benchmarking" if sweep else "●   Processing")
        self.summary.setText(
            f"{MODES[c.mode]}  ·  {size_label(c.mib)}  ·  {c.rounds} iterations  ·  "
            + (f"{c.repeats} trials per count" if sweep else "Single run")
        )
        self.progress.setValue(0)
        self.percent.setText("0%")
        for w in [*self.options, self.go, self.once, self.export]:
            w.setEnabled(False)
        self.cancel.setEnabled(True)
        self.started = perf_counter()
        self.job = Job(c, sweep)
        self.job.message.connect(self.receive)
        self.job.finished.connect(self.restore)
        self.job.start()

    def receive(self, kind, data):
        if kind == "allocated":
            self.allocated.setText(size_label(data))
        elif kind == "status":
            self.detail.setText(data)
        elif kind == "progress":
            fraction, p, trial, total, done, n = data
            self.progress.setValue(round(1000 * fraction))
            self.percent.setText(f"{fraction:.0%}")
            units = "rows" if self.mode.currentData() == "matrix" else "frames"
            self.detail.setText(
                f"{p} worker{'s' if p > 1 else ''}   ·   Trial {trial} of {total}   ·   {done:,} / {n:,} {units}"
            )
        elif kind == "result":
            self.results.append(data)
            i = self.table.rowCount()
            self.table.insertRow(i)
            cells = [
                str(data.workers),
                f"{data.seconds:.4f} s",
                f"{data.speedup:.2f}×" if data.speedup else "—",
                f"{data.efficiency_pct:.1f}%" if data.speedup else "—",
            ]
            for j, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if j == 2:
                    from PyQt6.QtGui import QColor

                    item.setForeground(QColor(MINT))
                self.table.setItem(i, j, item)
            self.table.scrollToBottom()
            self.redraw()
        elif kind == "finished":
            self.state.setText("●   Complete")
            best = min(self.results, key=lambda r: r.seconds)
            if len(self.results) > 1:
                self.detail.setText(
                    f"Outputs match   ·   Fastest at {best.workers} workers   ·   {best.speedup:.2f}× speedup"
                )
            else:
                self.detail.setText(
                    f"Completed in {best.seconds:.4f} s   ·   Output checksum {best.checksum[:12]}"
                )
            self.clock.setText(f"{data:.2f} s total")
        elif kind == "cancelled":
            self.state.setText("●   Cancelled")
            self.detail.setText("Cancelled. Shared memory released.")
        elif kind == "failure":
            self.state.setText("●   Failed")
            self.detail.setText("Run failed. Review settings and available memory.")
            if not self.closing:
                QMessageBox.warning(self, "Run failed", data)

    def abort(self):
        if self.job:
            self.job.stop.set()
            self.state.setText("●   Stopping")
            self.cancel.setEnabled(False)

    def restore(self):
        self.job.deleteLater()
        self.job = None
        self.allocated.setText("0 MiB")
        self.cancel.setEnabled(False)
        self.export.setEnabled(bool(self.results))
        for widget in self.options:
            widget.setEnabled(True)
        self.refresh_sizes()
        if self.closing:
            self.close()

    def export_results(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save results", "ramforge.csv", "CSV (*.csv)"
        )
        if path:
            try:
                export_csv(path, self.results)
                self.detail.setText("Results saved to CSV.")
            except OSError as exc:
                QMessageBox.warning(self, "Export failed", str(exc))

    def closeEvent(self, event):
        if self.job:
            self.closing = True
            self.abort()
            event.ignore()
        else:
            event.accept()


def launch():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = Window()
    window.show()
    return app.exec()
