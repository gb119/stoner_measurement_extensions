"""Exercise discovery, configuration and launcher integration for DAQ magnets."""

from dataclasses import replace
from importlib.resources import files

import pytest
from qtpy.QtWidgets import QComboBox, QPushButton, QToolBar
from stoner_measurement.app_config import (
    controller_instances,
    load_app_config,
    save_app_config,
    set_controller_instance,
)
from stoner_measurement.core.controller_providers import ControllerInstance
from stoner_measurement.ui.settings_dialog import SettingsDialog
from stoner_measurement.ui.widgets.daqmx_task_widget import (
    DaqmxChannelFamily,
    DaqmxDeviceInfo,
    DaqmxNamedResource,
    DaqmxSystemInfo,
    DaqmxTaskKind,
)
from stoner_measurement_daq_magnet.engine import DaqMagnetService
from stoner_measurement_daq_magnet.plugins import DaqSetFieldCommand
from stoner_measurement_daq_magnet.provider import DAQ_MAGNET_PROVIDER_ID


def test_installed_feature_enables_simulator_and_launcher_controls(
    managed_measurement_app, managed_qt_widget, qtbot
):
    first = managed_measurement_app()
    assert "daq_magnet" not in first._provider_controls
    assert not first._plugin_is_visible("daq_set_field", DaqSetFieldCommand())
    preferences = managed_qt_widget(SettingsDialog(parent=first))
    _, checked = preferences._provider_checkboxes["daq_magnet"]
    assert checked.isEnabled()
    assert not checked.isChecked()
    assert all(
        button.text() != "Configure…" for button in checked.parentWidget().findChildren(QPushButton)
    )
    checked.setChecked(True)
    preferences.accept()
    assert preferences.controller_configuration_changed
    config = load_app_config()
    [saved] = controller_instances(config)
    assert saved.settings["backend"] == "simulated"
    profile_id = config["controller_profiles"]["active"]
    set_controller_instance(config, profile_id, replace(saved, label="Old custom label"))
    save_app_config(config)
    first.shutdown()

    restarted = managed_measurement_app()
    controls = restarted._provider_controls["daq_magnet"]
    assert controls.name == "DAQ magnet"
    assert controls.open_action.isEnabled()
    assert any(controls.open_action in bar.actions() for bar in restarted.findChildren(QToolBar))
    assert not controls.open_action.icon().isNull()
    controls.open_action.trigger()
    panel = managed_qt_widget(controls.get_panel())
    assert panel.isVisible()
    assert [panel.tabs.tabText(i) for i in range(panel.tabs.count())] == [
        "Connection", "Configuration", "Control", "Chart"
    ]
    config_tabs = panel._settings.tabs
    assert [config_tabs.tabText(i) for i in range(config_tabs.count())] == [
        "Channels", "Limits", "Reversal"
    ]
    assert restarted._plugin_is_visible("daq_set_field", DaqSetFieldCommand())
    for entry in ("daq_set_field", "daq_field_scan", "daq_field_sweep", "daq_field_monitor"):
        assert restarted._plugin_manager.get(entry) is not None
    guide = files("stoner_measurement_daq_magnet").joinpath("guide.html")
    assert "NI-DAQmx" in guide.read_text(encoding="utf-8")
    service = restarted.controller_registry.require("daq_magnet", DaqMagnetService)
    assert service.state.connection == "disconnected"
    assert service.profile.backend == "simulated"
    panel._settings.fields["field_max"].setValue(0.75)
    panel.polling_interval.setValue(0.05)
    panel.save_button.click()
    qtbot.waitUntil(lambda: panel._message.text() == "Settings saved.")
    [saved] = controller_instances(load_app_config())
    assert saved.settings["field_limits"] == [-1.0, 0.75]
    assert saved.settings["polling_interval"] == pytest.approx(0.05)
    assert panel.target.maximum() == pytest.approx(0.75)

    panel.chart.recording.enabled.setChecked(True)
    panel.connection_button.click()
    qtbot.waitUntil(lambda: panel.connection_button.text() == "Disconnect")
    qtbot.waitUntil(panel.connection_button.isEnabled)
    assert not panel._settings.backend.isEnabled()
    assert panel.polling_interval.isEnabled()
    panel.polling_interval.setValue(0.2)
    panel.save_button.click()
    qtbot.waitUntil(lambda: panel._message.text() == "Settings saved.")
    first_sample = service.state.sample
    qtbot.waitUntil(lambda: service.state.sample is not first_sample)
    assert service.state.sample.monotonic_time - first_sample.monotonic_time >= 0.18
    with pytest.raises(RuntimeError, match="Disconnect the DAQ magnet"):
        service.configure({**service.settings, "calibration": "Changed"}).result(2)

    trace = restarted._engine.chart_trace("DAQ magnet chart")
    qtbot.waitUntil(lambda: trace.row_count >= 2)
    assert trace.df["Field"].iloc[0] == pytest.approx(0)
    panel.tabs.setCurrentWidget(panel.chart)
    qtbot.waitUntil(lambda: bool(panel.chart.plot.y_data("Field")))
    panel.chart.duration.setCurrentIndex(1)
    assert panel.chart.plot._axis_range("bottom") == (-600, 0)
    panel.close()
    rows = trace.row_count
    qtbot.waitUntil(lambda: trace.row_count > rows)
    assert service.state.connection == "connected"
    controls.open_action.trigger()
    panel.tabs.setCurrentIndex(0)
    panel.connection_button.click()
    qtbot.waitUntil(lambda: service.state.connection == "disconnected")
    panel.tabs.setCurrentWidget(panel.chart)
    [clear] = [button for button in panel.chart.findChildren(QPushButton) if button.text() == "Clear"]
    clear.click()
    assert not panel.chart.plot.trace_names
    assert trace.row_count > rows


def test_panel_discovers_ni_sources_and_saves_uncommissioned_hardware_profile(
    managed_measurement_app, managed_qt_widget, monkeypatch, qtbot
):
    snapshot = DaqmxSystemInfo(
        devices=(
            DaqmxDeviceInfo(
                "Dev1", analog_inputs=("Dev1/ai0",), analog_outputs=("Dev1/ao0", "Dev1/ao1")
            ),
        ),
        scales=("Hall calibration",),
        global_channels=(
            DaqmxNamedResource("Hall", DaqmxTaskKind.ACQUISITION, DaqmxChannelFamily.ANALOG),
        ),
        saved_tasks=(
            DaqmxNamedResource(
                "Supply",
                DaqmxTaskKind.OUTPUT,
                DaqmxChannelFamily.ANALOG,
                analog_outputs=("Demand",),
            ),
        ),
    )
    monkeypatch.setattr(
        "stoner_measurement_daq_magnet.settings.discover_daqmx_system", lambda: snapshot
    )
    config = load_app_config()
    set_controller_instance(config, None, ControllerInstance("daq_magnet", DAQ_MAGNET_PROVIDER_ID))
    save_app_config(config)
    app = managed_measurement_app()
    service = app.controller_registry.require("daq_magnet", DaqMagnetService)
    controls = app._provider_controls["daq_magnet"]
    controls.open_action.trigger()
    panel = managed_qt_widget(controls.get_panel())
    editor = panel._settings
    editor.backend.setCurrentIndex(editor.backend.findData("nidaqmx"))
    field = editor.channels["field"]
    qtbot.waitUntil(lambda: field.source.findText("MAX channel · Hall") >= 0)
    field.source.setCurrentIndex(field.source.findText("MAX channel · Hall"))
    field.scale.setCurrentIndex(field.scale.findData("Hall calibration"))
    output = editor.channels["output"]
    panel.tabs.setCurrentWidget(editor)
    editor.tabs.setCurrentIndex(0)
    assert output.isVisible()
    assert all(
        combo.parentWidget().layout().indexOf(combo) >= 0
        for combo in output.findChildren(QComboBox)
        if combo.isVisible()
    )
    output.source.setCurrentIndex(output.source.findText("MAX task · Supply / Demand"))
    fixed = editor.fixed_output
    assert not fixed.voltage.isEnabled()
    fixed.source.setCurrentIndex(fixed.source.findData({"channel": "Dev1/ao1"}))
    assert fixed.voltage.isEnabled()
    assert fixed.voltage.value() == pytest.approx(5.0)
    fixed.voltage.setValue(4.75)
    feedback = editor.channels["feedback"]
    feedback.source.setCurrentIndex(feedback.source.findText("Dev1/ai0"))
    editor.calibration.setText("Bench calibration")
    editor.readback_sample_rate.setValue(4800)
    editor.readback_samples.setValue(96)
    panel.tabs.setCurrentIndex(0)
    panel.save_button.click()
    qtbot.waitUntil(lambda: panel._message.text() == "Settings saved.")
    [saved] = controller_instances(load_app_config())
    assert saved.settings["output"] == {"task": "Supply", "task_channel": "Demand"}
    assert saved.settings["fixed_output"] == {
        "channel": "Dev1/ao1", "voltage": 4.75, "limits": [-5.0, 5.0]
    }
    assert saved.settings["field"]["global_channel"] == "Hall"
    assert saved.settings["field"]["scale"] == "Hall calibration"
    assert saved.settings["feedback"]["channel"] == "Dev1/ai0"
    assert saved.settings["commissioned"] is False
    assert saved.enabled

    panel.connection_button.click()
    qtbot.waitUntil(lambda: "commissioned before connecting" in panel._message.text())
    assert service.state.connection == "disconnected"
    with pytest.raises(RuntimeError, match="commissioned before connecting"):
        service.connect().result(2)

    app.shutdown()
    restarted = managed_measurement_app()
    restored = restarted.controller_registry.require("daq_magnet", DaqMagnetService)
    assert restored.settings == saved.settings
    assert restored.profile.fixed_output.voltage == pytest.approx(4.75)
    assert restored.profile.readback_sample_rate == pytest.approx(4800)
    assert restored.profile.readback_samples == 96
    assert restored.profile.backend == "nidaqmx"
    assert not restored.can_connect
    controls = restarted._provider_controls["daq_magnet"]
    assert controls.open_action.isEnabled()
    controls.open_action.trigger()
    panel = managed_qt_widget(controls.get_panel())
    fixed = panel._settings.fixed_output
    assert fixed.source.currentData() == {"channel": "Dev1/ao1"}
    assert fixed.voltage.value() == pytest.approx(4.75)
    fixed.source.setCurrentIndex(0)
    panel.save_button.click()
    qtbot.waitUntil(lambda: panel._message.text() == "Settings saved.")
    [saved] = controller_instances(load_app_config())
    assert "fixed_output" not in saved.settings
    assert restored.profile.fixed_output is None


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
