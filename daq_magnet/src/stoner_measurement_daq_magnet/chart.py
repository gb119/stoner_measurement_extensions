"""Rolling live chart and trace recording for a DAQ magnet panel."""

from collections import deque
from math import isfinite
from time import monotonic

from qtpy.QtCore import Qt, QTimer
from qtpy.QtGui import QBrush, QColor
from qtpy.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)
from stoner_measurement.ui.chart_trace_controls import ChartTraceControls
from stoner_measurement.ui.plot_widget import PlotWidget, configure_chart_legend
from stoner_measurement.ui.theme import colour

from stoner_measurement_daq_magnet.engine import FieldSample

_SERIES = (
    ("Field", "field", "T", "left", "trace_blue", "solid"),
    ("Demand", "demand", "T", "left", "trace_target", "dash"),
    ("Programming feedback", "output_voltage", "V", "electrical", "trace_purple", "solid"),
    ("Supply current", "supply_current", "A", "electrical", "trace_green", "solid"),
    ("Supply voltage", "supply_voltage", "V", "electrical", "trace_orange", "solid"),
)


class DaqMagnetChart(QWidget):
    """Chart recent controller readings and optionally record them to a named trace."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._history: deque[FieldSample] = deque()
        self._latest: FieldSample | None = None
        self._items: dict[str, QTreeWidgetItem] = {}

        self.duration = QComboBox(self)
        for minutes in (5, 10, 30, 60):
            self.duration.addItem(f"{minutes} min", minutes * 60)
        self.recording = ChartTraceControls(None, "DAQ magnet chart", self)
        clear = QPushButton("Clear", self)
        clear.clicked.connect(self._clear)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Duration", self))
        controls.addWidget(self.duration)
        controls.addWidget(self.recording, 1)
        controls.addWidget(clear)

        self.plot = PlotWidget(show_axis_controls=False, show_trace_table=False)
        self.plot.set_default_axis_labels("Time (s ago)", "Field (T)")
        self.plot.add_y_axis("electrical", "Current (A) / Voltage (V)")
        self.legend = QTreeWidget(self)
        configure_chart_legend(self.legend)
        self.legend.setRootIsDecorated(False)
        self.legend.setMinimumWidth(220)
        self.legend.itemChanged.connect(self._set_trace_visibility)
        content = QHBoxLayout()
        content.addWidget(self.plot, 4)
        content.addWidget(self.legend, 1)

        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addLayout(content, 1)
        self.duration.currentIndexChanged.connect(self._set_duration)
        self._set_duration()

        self._redraw_timer = QTimer(self)
        self._redraw_timer.setInterval(200)
        self._redraw_timer.timeout.connect(self._redraw)

    def collect(self, sample: FieldSample) -> None:
        """Record each fresh publication and keep up to ten chart points per second."""
        if self._latest is not None and sample.monotonic_time <= self._latest.monotonic_time:
            return
        self._latest = sample
        if not self._history or sample.monotonic_time - self._history[-1].monotonic_time >= 0.1:
            self._history.append(sample)
        self._trim(sample.monotonic_time)
        for name, attr, unit, *_ in _SERIES:
            value = getattr(sample, attr)
            if isfinite(value):
                self.recording.collect(name, value, unit)
        self.recording.commit(sample.timestamp.timestamp())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._redraw()
        self._redraw_timer.start()

    def hideEvent(self, event) -> None:
        self._redraw_timer.stop()
        super().hideEvent(event)

    def _trim(self, now: float) -> None:
        cutoff = now - self.duration.currentData()
        while self._history and self._history[0].monotonic_time < cutoff:
            self._history.popleft()

    def _set_duration(self) -> None:
        self.plot.set_rolling_time_window(self.duration.currentData())
        self._redraw()

    def _redraw(self) -> None:
        now = monotonic()
        self._trim(now)
        if self._latest is None:
            return
        times = [sample.monotonic_time - now for sample in self._history]
        for name, attr, unit, axis, role, style in _SERIES:
            value = getattr(self._latest, attr)
            values = [getattr(sample, attr) for sample in self._history]
            item = self._items.get(name)
            if item is None and not any(map(isfinite, values)):
                continue
            self.plot.set_trace(name, times, values)
            if item is None:
                self.plot.assign_trace_axes(name, y_axis=axis)
                self.plot.set_trace_style(name, colour=colour(role), line_style=style)
                item = QTreeWidgetItem([name])
                item.setForeground(0, QBrush(QColor(colour(role))))
                item.setCheckState(0, Qt.CheckState.Checked)
                self.legend.addTopLevelItem(item)
                self._items[name] = item
            reading = f"{value:.6g} {unit}" if times and isfinite(value) else "—"
            if item.text(1) != reading:
                item.setText(1, reading)

    def _set_trace_visibility(self, item: QTreeWidgetItem, column: int) -> None:
        if column == 0:
            self.plot.set_trace_visible(item.text(0), item.checkState(0) == Qt.CheckState.Checked)

    def _clear(self) -> None:
        self._history.clear()
        self._items.clear()
        self.legend.clear()
        self.plot.clear_all()
