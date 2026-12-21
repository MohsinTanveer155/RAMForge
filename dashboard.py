"""Small Qt-painted telemetry plots and a Matplotlib scaling chart."""

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

MINT = "#47e1ba"
BLUE = "#87adff"
GOLD = "#f3bf74"
DIM = "#96a7c0"
PANEL = "#141e2d"


class Logo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(40, 40)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        for y, c in [(18, "#209983"), (10, "#34c5a6"), (2, MINT)]:
            p.setBrush(QColor(c))
            p.drawPolygon(
                QPolygonF(
                    [
                        QPointF(x, y + dy)
                        for x, dy in [(2, 9), (20, 0), (38, 9), (20, 18)]
                    ]
                )
            )


class Trend(QWidget):
    def __init__(self, values, color):
        super().__init__()
        self.values, self.color = values, QColor(color)
        self.setFixedHeight(40)
        self.setMinimumWidth(50)

    def paintEvent(self, event):
        if len(self.values) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        line = QPainterPath()
        for i, v in enumerate(self.values):
            x = i * w / (len(self.values) - 1)
            y = (h - 4) * (1 - v / 100) + 2
            (line.lineTo if i else line.moveTo)(x, y)
        p.setPen(QPen(self.color, 1.7))
        p.drawPath(line)
        line.lineTo(w, h)
        line.lineTo(0, h)
        gradient = QLinearGradient(0, 0, 0, h)
        c = QColor(self.color)
        c.setAlpha(110)
        gradient.setColorAt(0, c)
        gradient.setColorAt(1, QColor("transparent"))
        p.fillPath(line, gradient)


class Chart(FigureCanvasQTAgg):
    def __init__(self):
        figure = Figure(figsize=(5, 2.4), dpi=100, facecolor=PANEL)
        super().__init__(figure)
        self.ax = figure.add_axes([0.12, 0.22, 0.83, 0.68])
        self.setMinimumSize(280, 180)

    def render_rows(self, rows, mode):
        ax = self.ax
        ax.clear()
        ax.set_facecolor(PANEL)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.tick_params(colors=DIM, labelsize=9, length=0, pad=8)
        ax.grid(axis="y", color="#2a384b", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.set_xlabel("Worker processes", color=DIM, fontsize=9, labelpad=7)
        unit = [" s", "×", "%"][mode]
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:g}" + unit))
        values = [
            (r.workers, (r.seconds, r.speedup, r.efficiency_pct)[mode]) for r in rows
        ]
        values = [(x, y) for x, y in values if y is not None]
        if values:
            x, y = zip(*values)
            color = [MINT, BLUE, GOLD][mode]
            labels = x
            if max(x) > 8:
                # Space the tested configurations equally on large workstations.
                x = tuple(range(len(labels)))
                values = list(zip(x, y))
            ax.set_xticks(x, labels=labels)
            ax.set_xlim(min(x) - 0.4, max(x) + 0.4)
            ax.set_ylim(0, max(y) * 1.32)
            ax.plot(x, y, "o-", lw=2.4, color=color, ms=7, mec=PANEL, mew=1.5)
            ax.fill_between(x, y, 0, color=color, alpha=0.075)
            for i, (a, b) in enumerate(values):
                if len(values) > 6 and i % 2 and i < len(values) - 1:
                    continue
                val = (
                    f"{b:.3f}" if mode == 0 else f"{b:.2f}" if mode == 1 else f"{b:.1f}"
                )
                ax.annotate(
                    val + unit,
                    (a, b),
                    xytext=(0, 10),
                    textcoords="offset points",
                    color="#e4ebf7",
                    size=9,
                    ha="center",
                    annotation_clip=False,
                )
        else:
            ax.set_xticks([])
            ax.set_yticks([])
            msg = (
                "Run a benchmark to compare worker counts."
                if not rows
                else "A benchmark includes the one-worker baseline."
            )
            ax.text(
                0.5,
                0.52,
                msg,
                ha="center",
                va="center",
                fontsize=9,
                color=DIM,
                transform=ax.transAxes,
            )
        self.draw_idle()
