"""Configure a DAQ magnet instance and discover its NI MAX resources."""

from __future__ import annotations

from collections.abc import Mapping
from concurrent.futures import Future
from threading import Thread

from qtpy.QtCore import QTimer
from qtpy.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from stoner_measurement.ui.font_aware_tabs import FontAwareTabWidget
from stoner_measurement.ui.widgets import SISpinBox
from stoner_measurement.ui.widgets.daqmx_task_widget import (
    DaqmxChannelFamily,
    DaqmxTaskKind,
    discover_daqmx_system,
)

from stoner_measurement_daq_magnet.instruments.profile import (
    DEFAULT_FIXED_OUTPUT_LIMITS,
    DEFAULT_READBACK_SAMPLE_RATE,
    DEFAULT_READBACK_SAMPLES,
    MAX_READBACK_SAMPLES,
)

_REVERSAL_LINE_LABELS = {
    "output": "Polarity output",
    "negative_output": "Optional negative pulse output",
    "permission": "Hardware permission input",
    "position": "Polarity position input",
}


def _number(value, unit="") -> SISpinBox:
    return SISpinBox(value=float(value), suffix=unit, siPrefix=bool(unit), decimals=8)


def _select(combo, options, value, *, select_first=True) -> None:
    combo.clear()
    for text, data in options:
        combo.addItem(text, data)
    if value and combo.findData(value) < 0:
        label = " / ".join(value.values()) if isinstance(value, dict) else str(value)
        combo.addItem(label, value)
    index = combo.findData(value)
    combo.setCurrentIndex(max(0, index) if select_first else index)


def _channel_selection(settings):
    return {
        key: settings[key]
        for key in ("channel", "global_channel", "task", "task_channel")
        if key in settings
    }


def _source_options(snapshot, *, output: bool, required: bool):
    kind = DaqmxTaskKind.OUTPUT if output else DaqmxTaskKind.ACQUISITION
    options = [("Select a channel" if required else "None", {})]
    for device in snapshot.devices:
        physical = device.analog_outputs if output else device.analog_inputs
        options.extend((name, {"channel": name}) for name in physical)
    for resource in snapshot.global_channels:
        if resource.task_kind == kind and resource.channel_family == DaqmxChannelFamily.ANALOG:
            options.append((f"MAX channel · {resource.name}", {"global_channel": resource.name}))
    for resource in snapshot.saved_tasks:
        channels = resource.analog_outputs if output else resource.analog_inputs
        for channel in channels:
            options.append(
                (
                    f"MAX task · {resource.name} / {channel}",
                    {"task": resource.name, "task_channel": channel},
                )
            )
    return options


class _VoltageSettings(QWidget):
    """Select a channel and its calibration for one analogue signal."""

    def __init__(self, settings, limits, *, output=False, required=False):
        super().__init__()
        self.output = output
        self.required = required
        if isinstance(settings, str):
            settings = {"channel": settings}
        settings = settings or {}
        form = QFormLayout(self)
        self.source = QComboBox(self)
        source = _channel_selection(settings)
        _select(self.source, [("Select a channel" if required else "None", {})], source)
        form.addRow("DAQmx channel", self.source)
        self.scale = QComboBox(self)
        self.scale.setToolTip("Use the selected MAX scale or inherit the channel's attached scale.")
        _select(self.scale, [("Use channel scale if defined", "")], settings.get("scale", ""))
        form.addRow("NI MAX scale", self.scale)
        low, high = settings.get("limits", limits)
        self.low, self.high = _number(low, "V"), _number(high, "V")
        form.addRow("Minimum DAQ voltage", self.low)
        form.addRow("Maximum DAQ voltage", self.high)
        if not output:
            self.terminal = QComboBox(self)
            _select(
                self.terminal,
                [
                    ("Use channel setting", ""),
                    ("Default", "DEFAULT"),
                    ("Referenced single-ended", "RSE"),
                    ("Non-referenced single-ended", "NRSE"),
                    ("Differential", "DIFF"),
                    ("Pseudo-differential", "PSEUDO_DIFF"),
                ],
                settings.get("terminal") or "",
            )
            form.addRow("Terminal configuration", self.terminal)
            self.gain = _number(settings.get("gain", 1.0))
            self.offset = _number(settings.get("offset", 0.0))
            form.addRow("Manual gain", self.gain)
            form.addRow("Manual offset", self.offset)

    def discover(self, snapshot):
        _select(
            self.source,
            _source_options(snapshot, output=self.output, required=self.required),
            self.source.currentData(),
        )
        _select(
            self.scale,
            [("Use channel scale if defined", ""), *((name, name) for name in snapshot.scales)],
            self.scale.currentData(),
        )

    def settings(self):
        source = self.source.currentData()
        if not source:
            if self.required:
                raise ValueError("Select the programming output and feedback channels.")
            return None
        result = dict(source)
        if scale := self.scale.currentData():
            result["scale"] = scale
        if not self.output:
            result["limits"] = [float(self.low.value()), float(self.high.value())]
            result["gain"] = float(self.gain.value())
            result["offset"] = float(self.offset.value())
            if terminal := self.terminal.currentData():
                result["terminal"] = terminal
        return result


class _FixedOutputSettings(QGroupBox):
    """Select an optional second output and its fixed DAQ voltage."""

    def __init__(self, settings, parent):
        super().__init__("Fixed output", parent)
        form = QFormLayout(self)
        self.source = QComboBox(self)
        self.source.setToolTip("Choose a separate analogue output on the same DAQ device.")
        _select(self.source, [("None", {})], _channel_selection(settings))
        self.voltage = _number(settings.get("voltage", 5.0), "V")
        self.voltage.setToolTip("Voltage applied from the first sample of each field operation.")
        low, high = settings.get("limits", DEFAULT_FIXED_OUTPUT_LIMITS)
        self.low, self.high = _number(low, "V"), _number(high, "V")
        form.addRow("DAQmx channel", self.source)
        form.addRow("Fixed voltage", self.voltage)
        form.addRow("Minimum DAQ voltage", self.low)
        form.addRow("Maximum DAQ voltage", self.high)
        self.source.currentIndexChanged.connect(self._source_changed)
        self._source_changed()

    def _source_changed(self):
        enabled = bool(self.source.currentData())
        for widget in (self.voltage, self.low, self.high):
            widget.setEnabled(enabled)

    def discover(self, snapshot):
        _select(
            self.source,
            _source_options(snapshot, output=True, required=False),
            self.source.currentData(),
        )

    def settings(self):
        if source := self.source.currentData():
            return {
                **source,
                "voltage": float(self.voltage.value()),
                "limits": [float(self.low.value()), float(self.high.value())],
            }
        return None


class DaqMagnetSettings(QWidget):
    """Edit the profile across the panel's Connection and Configuration pages."""

    def __init__(self, settings: Mapping, parent=None, *, discover=None):
        super().__init__(parent)
        self._discover = discover if discover is not None else discover_daqmx_system
        self._discovery = None
        self._timer = QTimer(self)
        self._timer.setInterval(75)
        self._timer.timeout.connect(self._poll_discovery)
        self._snapshot = None

        self.connection_page = QWidget()
        self.connection_layout = QVBoxLayout(self.connection_page)
        self.connection_form = QFormLayout()
        self._build_connection_fields(settings)
        self.connection_layout.addLayout(self.connection_form)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = FontAwareTabWidget(self)
        self._channels_page = self._channels_tab(settings)
        self._limits_page = self._limits_tab(settings)
        self._reversal_page = self._reversal_tab(settings.get("reversal") or {})
        self.tabs.addTab(self._channels_page, "Channels")
        self.tabs.addTab(self._limits_page, "Limits")
        self.tabs.addTab(self._reversal_page, "Reversal")
        layout.addWidget(self.tabs)
        self.backend.currentIndexChanged.connect(self._backend_changed)
        self._editable = True
        self._backend_changed()

    def _build_connection_fields(self, settings):
        page = self.connection_page
        form = self.connection_form
        self.backend = QComboBox(page)
        _select(
            self.backend,
            [("Simulator", "simulated"), ("NI-DAQmx", "nidaqmx")],
            settings.get("backend", "simulated"),
        )
        form.addRow("Backend", self.backend)
        self.programming = QComboBox(page)
        _select(
            self.programming,
            [("Supply current", "current"), ("Supply voltage", "voltage")],
            settings.get("command_kind", "current"),
        )
        form.addRow("Supply programming mode", self.programming)
        self.calibration = QLineEdit(str(settings.get("calibration", "")), page)
        form.addRow("Calibration revision", self.calibration)
        self.commissioned = QCheckBox("Confirm this hardware profile has been commissioned", page)
        self.commissioned.setChecked(settings.get("commissioned") is True)
        form.addRow(self.commissioned)

    def _channels_tab(self, settings):
        page = QWidget(self)
        layout = QVBoxLayout(page)
        header = QHBoxLayout()
        self.signal = QComboBox(page)
        self.channel_pages = QStackedWidget(page)
        self.channels = {}
        for key, title in (
            ("output", "Programming output"),
            ("feedback", "Programming voltage readback"),
            ("field", "Field readback"),
            ("current", "Supply current readback"),
            ("voltage", "Supply voltage readback"),
        ):
            output = key == "output"
            editor = _VoltageSettings(
                settings.get(key),
                settings.get("output_limits", (-5.0, 5.0)) if output else (-10.0, 10.0),
                output=output,
                required=key in {"output", "feedback"},
            )
            self.channels[key] = editor
            self.signal.addItem(title)
            self.channel_pages.addWidget(editor)
        programming = self.channels["output"]
        self.fixed_output = _FixedOutputSettings(settings.get("fixed_output") or {}, programming)
        programming.layout().addRow(self.fixed_output)
        self.signal.currentIndexChanged.connect(self.channel_pages.setCurrentIndex)
        self.refresh = QPushButton("Refresh NI MAX", page)
        self.refresh.clicked.connect(self._refresh)
        header.addWidget(self.signal, 1)
        header.addWidget(self.refresh)
        layout.addLayout(header)
        layout.addWidget(self.channel_pages)
        self.discovery_status = QLabel(page)
        self.discovery_status.setWordWrap(True)
        layout.addWidget(self.discovery_status)
        layout.addStretch(1)
        return page

    def _limits_tab(self, settings):
        page = QWidget()
        layout = QVBoxLayout(page)
        field_form = QFormLayout()
        timing_form = QFormLayout()
        for form in (field_form, timing_form):
            form.setHorizontalSpacing(8)
            form.setVerticalSpacing(7)
        columns = QHBoxLayout()
        columns.setSpacing(20)
        columns.addLayout(field_form, 1)
        columns.addLayout(timing_form, 1)
        layout.addLayout(columns)
        layout.addStretch(1)
        self.fields = {}
        low, high = settings.get("field_limits", (-1.0, 1.0))
        self._add_limit_fields(
            field_form, settings,
            (
                ("field_min", "Minimum field", low, "T"),
                ("field_max", "Maximum field", high, "T"),
                ("safe_field", "Safe field", 0.0, "T"),
                ("maximum_rate", "Maximum field rate", 2.0, "T/s"),
            ),
        )
        self.field_scale = QComboBox(page)
        self.field_scale.setToolTip("Choose an NI MAX supply-to-field scale or use manual conversion.")
        _select(
            self.field_scale, [("Manual", "")], settings.get("supply_field_scale", "")
        )
        field_form.addRow("Supply-to-field scale", self.field_scale)
        self._add_limit_fields(
            field_form, settings,
            (
                ("units_per_tesla", "Supply units per tesla", 1.0, ""),
                ("volts_per_unit", "DAQ volts per unit", 1.0, ""),
                ("voltage_offset", "DAQ voltage offset", 0.0, "V"),
                ("tesla_per_amp", "Coil-current conversion", 0.0, "T/A"),
            ),
        )
        self.fields["volts_per_unit"].setToolTip("DAQ volts per supply programming unit.")
        self.fields["tesla_per_amp"].setToolTip("Use zero to omit coil-current conversion.")

        self._add_limit_fields(
            timing_form, settings, (("sample_rate", "Waveform sample rate", 100.0, "Hz"),)
        )
        self.max_samples = QSpinBox(page)
        self.max_samples.setRange(2, 1_000_000)
        self.max_samples.setValue(int(settings.get("max_samples", 100_000)))
        timing_form.addRow("Waveform sample limit", self.max_samples)
        self.clock = QComboBox(page)
        self.clock.setEditable(True)
        _select(self.clock, [("Use AO clock", "")], settings.get("sample_clock", ""))
        for combo in (self.field_scale, self.clock):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(10)
        timing_form.addRow("AI sample clock", self.clock)
        self.readback_sample_rate = _number(
            settings.get("readback_sample_rate", DEFAULT_READBACK_SAMPLE_RATE), "Hz"
        )
        self.readback_samples = QSpinBox(page)
        self.readback_samples.setRange(1, MAX_READBACK_SAMPLES)
        self.readback_samples.setValue(int(settings.get("readback_samples", DEFAULT_READBACK_SAMPLES)))
        self.readback_samples.setToolTip("Samples per field average. Use one for an on-demand reading.")
        timing_form.addRow("Field readback sample rate", self.readback_sample_rate)
        timing_form.addRow("Field readback samples", self.readback_samples)
        self._add_limit_fields(
            timing_form, settings,
            (
                ("settle_tolerance", "Field tolerance", 0.005, "T"),
                ("settle_dwell", "Settling dwell", 0.05, "s"),
                ("max_sample_age", "Maximum sample age", 0.5, "s"),
                ("feedback_tolerance", "Output feedback tolerance", 0.02, "V"),
            ),
        )
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def _add_limit_fields(self, form, settings, fields):
        for key, label, default, unit in fields:
            self.fields[key] = _number(settings.get(key, default) or 0, unit)
            form.addRow(label, self.fields[key])

    def _reversal_tab(self, settings):
        page = QWidget(self)
        form = QFormLayout(page)
        self.reverse = QCheckBox("Use a unipolar supply with a reversing unit", page)
        self.reverse.setChecked(bool(settings))
        form.addRow(self.reverse)
        self.reversal_lines = {}
        for key, label in _REVERSAL_LINE_LABELS.items():
            combo = QComboBox(page)
            if key != "negative_output":
                combo.setPlaceholderText("Select a line")
            self.reversal_lines[key] = combo
            self._set_reversal_options(key, (), settings.get(key))
            form.addRow(label, combo)
        self.reversal_values = {}
        for key, label in (
            ("positive_level", "High output selects positive polarity"),
            ("permission_level", "High input grants permission"),
            ("positive_feedback", "High input confirms positive polarity"),
        ):
            check = QCheckBox(label, page)
            check.setChecked(settings.get(key, True))
            self.reversal_values[key] = check
            form.addRow(check)
        self.reversal_numbers = {}
        for key, label, unit, default in (
            ("max_switch_current", "Maximum switch current", "A", 0),
            ("settle_seconds", "Polarity confirmation timeout", "s", 1),
            ("pulse_seconds", "Pulse duration", "s", 0),
        ):
            self.reversal_numbers[key] = _number(settings.get(key, default), unit)
            form.addRow(label, self.reversal_numbers[key])
        self.reverse.toggled.connect(self._update_reversal_controls)
        for combo in self.reversal_lines.values():
            combo.currentIndexChanged.connect(self._update_reversal_controls)
        self._update_reversal_controls()
        return page

    def _set_reversal_options(self, key, lines, selected):
        optional = key == "negative_output"
        options = [("None", "")] if optional else []
        options.extend((line, line) for line in lines)
        _select(self.reversal_lines[key], options, selected, select_first=optional)

    def _update_reversal_controls(self):
        enabled = self.reverse.isChecked()
        for combo in self.reversal_lines.values():
            combo.setEnabled(enabled)
        for key, line in (
            ("positive_level", "output"),
            ("permission_level", "permission"),
            ("positive_feedback", "position"),
        ):
            self.reversal_values[key].setEnabled(
                enabled and bool(self.reversal_lines[line].currentData())
            )
        pulsed = bool(self.reversal_lines["negative_output"].currentData())
        self.reversal_values["positive_level"].setText(
            "Pulse outputs are active high" if pulsed else "High output selects positive polarity"
        )
        for key in ("max_switch_current", "settle_seconds"):
            self.reversal_numbers[key].setEnabled(enabled)
        self.reversal_numbers["pulse_seconds"].setEnabled(
            enabled and pulsed and bool(self.reversal_lines["output"].currentData())
        )

    def _backend_changed(self):
        hardware = self.backend.currentData() == "nidaqmx"
        self.programming.setEnabled(hardware and self._editable)
        self.commissioned.setEnabled(hardware and self._editable)
        self.tabs.setTabEnabled(self.tabs.indexOf(self._channels_page), hardware)
        self.tabs.setTabEnabled(self.tabs.indexOf(self._reversal_page), hardware)
        if self.window().isVisible():
            self.discover_if_needed()

    def set_editable(self, editable: bool) -> None:
        """Lock profile edits while tasks are open, keeping pages inspectable."""
        if editable == self._editable:
            return
        self._editable = editable
        hardware = self.backend.currentData() == "nidaqmx"
        self.backend.setEnabled(editable)
        self.calibration.setEnabled(editable)
        self.programming.setEnabled(editable and hardware)
        self.commissioned.setEnabled(editable and hardware)
        for page in (self._channels_page, self._limits_page, self._reversal_page):
            page.setEnabled(editable)

    def discover_if_needed(self) -> None:
        """Discover NI MAX resources when the hardware editor is first opened."""
        if self._editable and self.backend.currentData() == "nidaqmx" and self._snapshot is None:
            self._refresh()

    def _refresh(self):
        if self._discovery is not None:
            return
        self.refresh.setEnabled(False)
        self.discovery_status.setText("Discovering NI-DAQmx resources…")
        result = Future()
        self._discovery = result
        discover = self._discover

        def run():
            try:
                result.set_result(discover())
            except Exception as error:  # noqa: BLE001
                # Report discovery errors through the editor's future.
                result.set_exception(error)

        Thread(target=run, name="Discover DAQ magnet channels", daemon=True).start()
        self._timer.start()

    def _poll_discovery(self):
        if not self._discovery.done():
            return
        self._timer.stop()
        result, self._discovery = self._discovery, None
        self.refresh.setEnabled(True)
        try:
            snapshot = result.result()
        except Exception as error:  # noqa: BLE001
            # Present discovery failures instead of raising them in the Qt event loop.
            self.discovery_status.setText(str(error))
            return
        self._snapshot = snapshot
        for channel in self.channels.values():
            channel.discover(snapshot)
        self.fixed_output.discover(snapshot)
        _select(
            self.field_scale,
            [("Manual", ""), *((name, name) for name in snapshot.scales)],
            self.field_scale.currentData(),
        )
        clock = self._clock_name()
        terminals = sorted({name for device in snapshot.devices for name in device.terminals})
        _select(
            self.clock, [("Use AO clock", ""), *((name, name) for name in terminals)], clock
        )
        for key, combo in self.reversal_lines.items():
            attribute = (
                "digital_outputs" if key in {"output", "negative_output"} else "digital_inputs"
            )
            lines = sorted(
                {
                    line
                    for device in snapshot.devices
                    for line in getattr(device, attribute)
                    if "/line" in line
                }
            )
            self._set_reversal_options(key, lines, combo.currentData())
        self.discovery_status.setText(
            "\n".join(snapshot.warnings) or f"{len(snapshot.devices)} DAQmx device(s) discovered."
        )

    def _clock_name(self):
        text = self.clock.currentText().strip()
        index = self.clock.currentIndex()
        return self.clock.itemData(index) if text == self.clock.itemText(index) else text

    def collect(self, previous: Mapping) -> dict:
        """Read profile fields without changing the service or opening hardware."""
        values = {key: float(widget.value()) for key, widget in self.fields.items()}
        values["field_limits"] = [values.pop("field_min"), values.pop("field_max")]
        values["backend"] = self.backend.currentData()
        values["max_samples"] = self.max_samples.value()
        values["readback_sample_rate"] = float(self.readback_sample_rate.value())
        values["readback_samples"] = self.readback_samples.value()
        if values["backend"] == "simulated":
            previous = previous if previous.get("backend", "simulated") == "simulated" else {}
            values["calibration"] = self.calibration.text().strip() or "simulation"
            return {**previous, **values}
        values.update(
            command_kind=self.programming.currentData(),
            calibration=self.calibration.text().strip(),
            commissioned=self.commissioned.isChecked(),
            supply_field_scale=self.field_scale.currentData(),
            sample_clock=self._clock_name(),
        )
        for key, editor in self.channels.items():
            values[key] = editor.settings()
        output = self.channels["output"]
        values["output_limits"] = [float(output.low.value()), float(output.high.value())]
        if fixed_output := self.fixed_output.settings():
            values["fixed_output"] = fixed_output
        if self.reverse.isChecked():
            values["reversal"] = self._collect_reversal()
        return values

    def _collect_reversal(self):
        lines = {key: combo.currentData() for key, combo in self.reversal_lines.items()}
        missing = [
            _REVERSAL_LINE_LABELS[key].lower()
            for key in ("output", "permission", "position")
            if not lines[key]
        ]
        if missing:
            raise ValueError(f"Select the required reversal lines ({', '.join(missing)}).")
        numbers = {key: float(spin.value()) for key, spin in self.reversal_numbers.items()}
        if not lines["negative_output"]:
            numbers["pulse_seconds"] = 0.0
        return {
            **lines,
            **{key: check.isChecked() for key, check in self.reversal_values.items()},
            **numbers,
        }
