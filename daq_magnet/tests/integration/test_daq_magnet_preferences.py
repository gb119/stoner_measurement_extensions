"""Exercise discovery, configuration and launcher integration for DAQ magnets."""

from copy import deepcopy
from importlib.resources import files

import pytest
from qtpy.QtWidgets import QDialog, QPushButton, QToolBar
from stoner_measurement_daq_magnet.engine import DaqMagnetService
from stoner_measurement_daq_magnet.plugins import DaqSetFieldCommand
from stoner_measurement_daq_magnet.settings import DaqMagnetSettingsDialog

from stoner_measurement.app_config import controller_instances, load_app_config
from stoner_measurement.ui.settings_dialog import SettingsDialog
from stoner_measurement.ui.widgets.daqmx_task_widget import (
    DaqmxChannelFamily,
    DaqmxDeviceInfo,
    DaqmxNamedResource,
    DaqmxSystemInfo,
    DaqmxTaskKind,
)


def test_installed_feature_enables_simulator_and_launcher_controls(
    managed_measurement_app, managed_qt_widget, monkeypatch
):
    config = {}
    monkeypatch.setattr("stoner_measurement.app.load_app_config", lambda: deepcopy(config))
    monkeypatch.setattr(
        "stoner_measurement.ui.settings_dialog.load_app_config", lambda: deepcopy(config)
    )
    monkeypatch.setattr(
        "stoner_measurement.ui.settings_dialog.save_app_config",
        config.update,
    )
    first = managed_measurement_app()
    assert "daq_magnet" not in first._provider_controls
    assert not first._plugin_is_visible("daq_set_field", DaqSetFieldCommand())
    preferences = managed_qt_widget(SettingsDialog(parent=first))
    _, checked = preferences._provider_checkboxes["daq_magnet"]
    assert checked.isEnabled()
    assert not checked.isChecked()
    checked.setChecked(True)
    preferences.accept()
    assert preferences.controller_configuration_changed
    [saved] = controller_instances(config)
    assert saved.settings["backend"] == "simulated"
    first.shutdown()

    restarted = managed_measurement_app()
    controls = restarted._provider_controls["daq_magnet"]
    assert controls.open_action.isEnabled()
    assert any(controls.open_action in bar.actions() for bar in restarted.findChildren(QToolBar))
    controls.open_action.trigger()
    assert controls.get_panel().isVisible()
    assert restarted._plugin_is_visible("daq_set_field", DaqSetFieldCommand())
    for entry in ("daq_set_field", "daq_field_scan", "daq_field_sweep", "daq_field_monitor"):
        assert restarted._plugin_manager.get(entry) is not None
    guide = files("stoner_measurement_daq_magnet").joinpath("guide.html")
    assert "NI-DAQmx" in guide.read_text(encoding="utf-8")
    service = restarted.controller_registry.require("daq_magnet", DaqMagnetService)
    assert service.state.connection == "disconnected"
    assert service.profile.backend == "simulated"


def test_preferences_dialog_discovers_ni_sources_and_saves_hardware_settings(
    managed_qt_widget, qtbot
):
    snapshot = DaqmxSystemInfo(
        devices=(
            DaqmxDeviceInfo("Dev1", analog_inputs=("Dev1/ai0",), analog_outputs=("Dev1/ao0",)),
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
    dialog = managed_qt_widget(DaqMagnetSettingsDialog("Coil", {}, discover=lambda: snapshot))
    dialog.backend.setCurrentIndex(dialog.backend.findData("nidaqmx"))
    field = dialog.channels["field"]
    qtbot.waitUntil(lambda: field.source.findText("MAX channel · Hall") >= 0)
    field.source.setCurrentIndex(field.source.findText("MAX channel · Hall"))
    field.scale.setCurrentIndex(field.scale.findData("Hall calibration"))
    output = dialog.channels["output"]
    output.source.setCurrentIndex(output.source.findText("MAX task · Supply / Demand"))
    feedback = dialog.channels["feedback"]
    feedback.source.setCurrentIndex(feedback.source.findText("Dev1/ai0"))
    dialog.calibration.setText("Bench calibration")
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.settings["output"] == {"task": "Supply", "task_channel": "Demand"}
    assert dialog.settings["field"]["global_channel"] == "Hall"
    assert dialog.settings["field"]["scale"] == "Hall calibration"
    assert dialog.settings["feedback"]["channel"] == "Dev1/ai0"
    assert dialog.settings["commissioned"] is False


def test_preferences_configure_saves_uncommissioned_hardware_profile(
    managed_measurement_app, managed_qt_widget, monkeypatch
):
    app = managed_measurement_app()
    preferences = managed_qt_widget(SettingsDialog(parent=app))
    _, checkbox = preferences._provider_checkboxes["daq_magnet"]
    checkbox.setChecked(True)

    def configure(dialog):
        dialog.label = "Bench magnet"
        dialog.settings = {"backend": "nidaqmx", "commissioned": False}
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(DaqMagnetSettingsDialog, "exec", configure)
    form = checkbox.parentWidget()
    [button] = [button for button in form.findChildren(QPushButton) if button.text() == "Configure…"]
    button.click()

    assert checkbox.text() == "Enable Bench magnet"
    assert not checkbox.isEnabled()
    assert not checkbox.isChecked()
    preferences.accept()
    [saved] = controller_instances(load_app_config(), include_disabled=True)
    assert saved.instance_id == "daq_magnet"
    assert saved.provider_id == "stoner_measurement.daq_magnet"
    assert saved.label == "Bench magnet"
    assert saved.settings == {"backend": "nidaqmx", "commissioned": False}
    assert not saved.enabled


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
