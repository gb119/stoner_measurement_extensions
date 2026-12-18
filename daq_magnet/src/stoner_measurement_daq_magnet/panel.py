"""Manual control and readback for one configured DAQ magnet."""

from __future__ import annotations

import math
from time import monotonic

from qtpy.QtCore import Qt, QTimer, Slot
from qtpy.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from stoner_measurement.ui.font_aware_tabs import FontAwareTabWidget
from stoner_measurement.ui.widgets import SISpinBox
from stoner_measurement.ui.widgets.make_safe_button import MakeSafeButton

from stoner_measurement_daq_magnet.chart import DaqMagnetChart
from stoner_measurement_daq_magnet.engine import (
    DEFAULT_POLLING_INTERVAL,
    DaqMagnetService,
    DaqMagnetState,
)
from stoner_measurement_daq_magnet.icon import make_daq_magnet_icon
from stoner_measurement_daq_magnet.instruments.profile import FieldSegment
from stoner_measurement_daq_magnet.settings import DaqMagnetSettings


class DaqMagnetPanel(QWidget):
    """Configure, operate and chart an application-scoped DAQ magnet.

    Use Connection to select a backend and connect, Configuration to edit the
    hardware profile, Control to operate the magnet, and Chart to view or record
    readings. The shared service and chart recording continue while hidden.
    """

    def __init__(self, service: DaqMagnetService, *, save_settings=None) -> None:
        super().__init__()
        self._service = service
        self._save_settings = save_settings
        self._pending = None
        self._displayed_profile = None
        self.setWindowTitle("DAQ Magnet Control")
        self.setWindowIcon(make_daq_magnet_icon())
        self.resize(800, 540)

        self._settings = DaqMagnetSettings(service.settings, self)
        self.tabs = FontAwareTabWidget(self)
        self.tabs.addTab(self._build_connection_tab(), "Connection")
        self.tabs.addTab(self._settings, "Configuration")
        self.tabs.addTab(self._build_control_tab(), "Control")
        self.chart = DaqMagnetChart(self)
        self.tabs.addTab(self.chart, "Chart")

        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        footer = QHBoxLayout()
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        footer.addWidget(self.status, 1)
        hide = QPushButton("Hide", self)
        hide.clicked.connect(self.hide)
        footer.addWidget(hide)
        layout.addLayout(footer)

        self._action_timer = QTimer(self)
        self._action_timer.setInterval(30)
        self._action_timer.timeout.connect(self._finish_action)
        self._readback_timer = QTimer(self)
        self._readback_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._readback_timer.timeout.connect(self._poll_readbacks)
        self._service.publisher.updated.connect(self._refresh, Qt.ConnectionType.QueuedConnection)
        self._refresh(service.state)

    def _build_connection_tab(self) -> QWidget:
        page = self._settings.connection_page
        form = self._settings.connection_form
        self.polling_interval = SISpinBox(
            page, value=DEFAULT_POLLING_INTERVAL, suffix="s", siPrefix=True, decimals=6
        )
        self.polling_interval.setMinimum(0.001)
        self.polling_interval.setMaximum(60.0)
        self.polling_interval.setValue(self._service.polling_interval)
        save_text = "Save Settings" if self._save_settings is not None else "Apply Settings"
        self.polling_interval.setToolTip(
            "Time between Control tab updates. Idle backend reads may be more frequent "
            "to keep samples fresh. "
            f"Use {save_text} to apply changes while connected."
        )
        form.addRow("Polling interval", self.polling_interval)

        actions = QHBoxLayout()
        self.connection_button = QPushButton("Connect", page)
        self.connection_button.clicked.connect(self._connect_or_disconnect)
        actions.addWidget(self.connection_button)
        self.save_button = QPushButton(save_text, page)
        self.save_button.clicked.connect(self._save_configuration)
        actions.addWidget(self.save_button)
        actions.addStretch(1)

        layout = self._settings.connection_layout
        layout.addLayout(actions)
        self._message = QLabel(page)
        self._message.setWordWrap(True)
        self._message.hide()
        layout.addWidget(self._message)
        layout.addStretch(1)
        return page

    def _build_control_tab(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)
        form = QFormLayout()
        self.calibration = QLabel(page)
        self.reading = QLabel(page)
        self.supply = QLabel(page)
        self.demand = QLabel(page)
        self.target = SISpinBox(page, suffix="T", siPrefix=True)
        self.rate = SISpinBox(page, suffix="T/s", siPrefix=True)
        form.addRow("Calibration", self.calibration)
        form.addRow("Field readback", self.reading)
        form.addRow("Supply readback", self.supply)
        form.addRow("Active field demand", self.demand)
        form.addRow("Target field", self.target)
        form.addRow("Maximum ramp rate", self.rate)
        layout.addLayout(form)
        actions = QHBoxLayout()
        self.ramp_button = QPushButton("Ramp and Hold", page)
        self.stop_button = QPushButton("Stop Ramp", page)
        self.recover_button = QPushButton("Verify Output", page)
        self.recover_button.setToolTip("Verify the main programming output through its readback.")
        self.make_safe_button = MakeSafeButton(self._service, page)
        self.ramp_button.clicked.connect(self._ramp)
        self.stop_button.clicked.connect(self._service.stop)
        self.recover_button.clicked.connect(self._recover)
        for button in (
            self.ramp_button,
            self.stop_button,
            self.recover_button,
            self.make_safe_button,
        ):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addStretch(1)
        return page

    def _update_profile(self) -> None:
        profile = self._service.profile
        if profile is self._displayed_profile:
            return
        initial = self._displayed_profile is None
        self._displayed_profile = profile
        self.calibration.setText(f"{profile.calibration} · {profile.command_kind} programming")
        self.target.setOpts(
            bounds=profile.field_limits, value=profile.safe_field if initial else self.target.value()
        )
        self.rate.setOpts(
            bounds=(profile.maximum_rate / profile.max_samples, profile.maximum_rate),
            value=profile.maximum_rate if initial else self.rate.value(),
        )

    @Slot()
    def _connect_or_disconnect(self) -> None:
        try:
            if self._service.state.connection == "connected":
                future = self._service.disconnect()
            else:
                future = self._service.configure(self._collect_settings(), connect=True)
            self._watch_action(future)
        except (KeyError, TypeError, ValueError, RuntimeError) as error:
            self._show_message(str(error))

    @Slot()
    def _save_configuration(self) -> None:
        try:
            self._watch_action(self._service.configure(self._collect_settings()), save=True)
        except (KeyError, TypeError, ValueError, RuntimeError) as error:
            self._show_message(str(error))

    def _collect_settings(self) -> dict:
        settings = self._service.settings
        if self._service.can_configure:
            settings = self._settings.collect(settings)
        settings["polling_interval"] = float(self.polling_interval.value())
        return settings

    @Slot()
    def _recover(self) -> None:
        try:
            self._watch_action(self._service.recover())
        except RuntimeError as error:
            self.status.setText(str(error))

    def _watch_action(self, future, *, save=False) -> None:
        self._pending = future, save
        self._show_message("")
        self._refresh(self._service.state)
        self._action_timer.start()

    def _show_message(self, message: str) -> None:
        self._message.setText(message)
        self._message.setVisible(bool(message))

    def _finish_action(self) -> None:
        future, save = self._pending
        if not future.done():
            return
        self._pending = None
        self._action_timer.stop()
        self._refresh(self._service.state)
        try:
            future.result()
        except Exception as error:  # noqa: BLE001
            self._show_message(str(error))
        else:
            if save:
                self._persist_configuration()

    def _persist_configuration(self) -> None:
        if self._save_settings is None:
            self._show_message("Settings applied.")
            return
        try:
            self._save_settings(self._service.settings)
        except (OSError, ValueError) as error:
            self._show_message(f"Settings applied for this session. Saving failed. {error}")
        else:
            self._show_message("Settings saved.")

    @Slot()
    def _ramp(self) -> None:
        try:
            self._service.begin(
                (FieldSegment(float(self.target.value()), float(self.rate.value())),)
            )
        except (ValueError, RuntimeError) as error:
            self.status.setText(str(error))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._refresh(self._service.state)
        self._settings.discover_if_needed()

    @Slot()
    def _poll_readbacks(self) -> None:
        self._show_readbacks(self._service.state)

    def _update_readback_polling(self, state: DaqMagnetState) -> None:
        if state.connection != "connected":
            self._readback_timer.stop()
            self._show_readbacks(state)
            return

        was_polling = self._readback_timer.isActive()
        if not was_polling:
            self._show_readbacks(state)
        requested_seconds = min(self._service.polling_interval, self.polling_interval.maximum())
        interval_ms = math.ceil(requested_seconds * 1000)
        if not was_polling or self._readback_timer.interval() != interval_ms:
            self._readback_timer.start(interval_ms)

    def _show_readbacks(self, state: DaqMagnetState) -> None:
        sample = state.sample
        if sample is None:
            self.reading.setText("Unavailable")
            self.supply.setText("Unavailable")
            self.demand.setText("Unavailable")
        else:
            stale = (
                state.connection != "connected"
                or monotonic() - sample.monotonic_time > self._service.profile.max_sample_age
            )
            provenance = f"last valid {sample.source}" if stale else sample.source
            self.reading.setText(f"{sample.field:.6g} T ({provenance})")
            supply = [
                f"{value:.6g} {unit}"
                for value, unit in ((sample.supply_current, "A"), (sample.supply_voltage, "V"))
                if math.isfinite(value)
            ]
            self.supply.setText(", ".join(supply) or "Unavailable")
            self.demand.setText(f"{sample.demand:.6g} T · {sample.output_voltage:.6g} V feedback")

    def _show_status(self, state: DaqMagnetState) -> None:
        details = [state.connection]
        if state.phase is not None:
            details.append(state.phase.value)
        if state.owner is not None:
            details.append("Manual" if state.owner == "Manual" else "Owned by operation")
        if state.output_confirmed:
            details.append(
                "Programming output verified" if self._service.profile.fixed_output else "Output verified"
            )
        if state.message:
            details.append(state.message)
        self.status.setText(" · ".join(details))

    @Slot(object)
    def _refresh(self, state: DaqMagnetState) -> None:
        self._update_profile()
        self._update_readback_polling(state)
        self._show_status(state)
        connected = state.connection == "connected"
        if connected and state.sample is not None:
            self.chart.collect(state.sample)
        active = state.owner is not None
        pending = self._pending is not None
        editable = self._service.can_configure and not pending
        self._settings.set_editable(editable)
        self.polling_interval.setEnabled(not pending and (editable or connected))
        self.save_button.setEnabled(not active and not pending and (editable or connected))
        self.connection_button.setText("Disconnect" if connected else "Connect")
        self.connection_button.setEnabled(not active and not pending and (connected or editable))
        self.ramp_button.setEnabled(connected and not active and not pending)
        self.target.setEnabled(not active)
        self.rate.setEnabled(not active)
        self.stop_button.setEnabled(active)
        self.recover_button.setEnabled(not active and not pending and state.connection == "error")
        self.make_safe_button._refresh_button()
