"""Exercise discovery and historical X-ray sequences through the launcher."""

import json

import pytest
from qtpy.QtWidgets import QMessageBox
from stoner_measurement_xray.controller import XrayControllerEngine
from stoner_measurement_xray.controller.config import save_xray_controller_config
from stoner_measurement_xray.instruments import SimulatedXrayDiffractometer
from stoner_measurement_xray.plugins.read import ReadDiffractometerCommand
from stoner_measurement_xray.plugins.scan import XrayDiffractometerScanPlugin
from stoner_measurement_xray.plugins.set_angle import SetDiffractometerCommand
from stoner_measurement_xray.provider import XRAY_INSTANCE_ID, XRAY_PROVIDER

from stoner_measurement.app import MeasurementApp
from stoner_measurement.app_config import save_app_config
from stoner_measurement.core.controller_providers import ControllerUnavailable
from stoner_measurement.core.serializer import sequence_from_json, sequence_to_json
from stoner_measurement.plugins.command.make_safe import MakeSafeCommand
from stoner_measurement.scan.list_generator import ListScanGenerator
from stoner_measurement.ui.settings_dialog import SettingsDialog

_OLD_MODULES = {
    XrayDiffractometerScanPlugin.__module__: "stoner_measurement.plugins.state_scan.xray_diffractometer",
    ReadDiffractometerCommand.__module__: "stoner_measurement.plugins.command.read_diffractometer",
    SetDiffractometerCommand.__module__: "stoner_measurement.plugins.command.set_diffractometer",
}


def _old_class_paths(text):
    for new, old in _OLD_MODULES.items():
        text = text.replace(f"{new}:", f"{old}:")
    return text


@pytest.fixture
def launch(managed_qt_widget):
    apps = []

    def create():
        app = managed_qt_widget(MeasurementApp())
        apps.append(app)
        return app

    yield create
    for app in reversed(apps):
        app.shutdown()


def test_legacy_scan_set_and_read_work_without_opening_the_panel(launch, qtbot):
    save_xray_controller_config({
        "connection": {"instrument": "Simulated"},
        "motion": {"enabled": True, "speed_deg_per_min": 60.0, "theta": {"steps_per_degree": 500}},
        "polling_rate_hz": 0,
        "count": {"duration_s": 0.01},
    })
    app = launch()
    engine = app._engine
    registry = app.controller_registry
    assert registry.provider(XRAY_PROVIDER.provider_id) is XRAY_PROVIDER
    service = registry.require(XRAY_INSTANCE_ID, XrayControllerEngine)
    controls = app._provider_controls[XRAY_INSTANCE_ID]
    assert controls.panel is None
    assert service.connected_driver is None
    assert service.mechanics.motion_enabled
    assert service.mechanics.theta.steps_per_degree == 500
    assert not controls.open_action.icon().isNull()
    assert app._toolbar.widgetForAction(controls.open_action) is not None

    set_angle = app._plugin_manager.get("set_diffractometer")
    set_angle.instance_name = "set_angle"
    set_angle.setpoint_expr = "0.02"
    scan = app._plugin_manager.get("xray_diffractometer_scan")
    scan.instance_name = "xray_scan"
    scan.count_time = 0.01
    scan.scan_generator = ListScanGenerator(stages=[(0.04, True), (0.06, True)])
    read = app._plugin_manager.get("read_diffractometer")
    read.instance_name = "read_counts"

    old_json = _old_class_paths(json.dumps(sequence_to_json([set_angle, (scan, [read])])))
    restored = sequence_from_json(json.loads(old_json))
    set_angle, (scan, [read]) = restored
    assert isinstance(set_angle, SetDiffractometerCommand)
    assert isinstance(scan, XrayDiffractometerScanPlugin)
    assert isinstance(read, ReadDiffractometerCommand)
    for step in (set_angle, scan, read):
        engine.add_plugin(step.instance_name, step)
    script = _old_class_paths(engine.generate_sequence_code(restored, {}))
    for step in (set_angle, scan, read):
        engine.namespace.pop(step.instance_name)
    failures = []
    engine.script_failed.connect(failures.append)
    with qtbot.waitSignal(engine.script_finished, timeout=8000):
        engine.run_script(script)
    assert not failures, failures
    assert isinstance(service.connected_driver, SimulatedXrayDiffractometer)
    assert engine.namespace["xray_scan"].data.row_count == 2
    assert engine.namespace["read_counts"].value >= 0
    assert controls.panel is None

    controls.open_action.trigger()
    assert controls.panel._engine is service
    assert controls.indicator.status_text in {"connected", "polling"}
    assert controls.make_safe_action is controls.panel.make_safe_button.action
    controls.panel.close()
    assert not controls.panel._view_subscribed
    assert registry.require(XRAY_INSTANCE_ID, XrayControllerEngine) is service
    assert service.connected_driver is not None
    service.set_count_duration(0.125)
    controls.open_action.trigger()
    assert controls.panel._view_subscribed
    assert controls.panel._duration_spin.value() == pytest.approx(0.125)

    legacy_safe = MakeSafeCommand()
    legacy_safe.temperature = legacy_safe.magnet = legacy_safe.motor = False
    legacy_safe.xray = True
    restored_safe = MakeSafeCommand.from_json(legacy_safe.to_json())
    restored_safe.sequence_engine = engine
    restored_safe.execute()
    qtbot.waitUntil(lambda: any(
        box.windowTitle() == "Make Safe" and "X-ray" in box.text()
        for box in app.findChildren(QMessageBox)
    ))
    controls.panel.deleteLater()
    qtbot.waitUntil(lambda: controls.panel is None)
    assert controls.make_safe_action in controls._menu.actions()
    controls.open_action.trigger()
    assert controls.panel._engine is service
    app.shutdown()
    assert service.connected_driver is None


def test_disabled_legacy_feature_can_be_reenabled_in_preferences(launch, managed_qt_widget):
    save_app_config({"features": {"xray": False}})
    app = launch()

    assert XRAY_INSTANCE_ID not in app._provider_controls
    assert app._plugin_manager.get("xray_diffractometer_scan") is None
    scan = XrayDiffractometerScanPlugin()
    scan.sequence_engine = app._engine
    with pytest.raises(ControllerUnavailable, match="No controller instance 'xray'"):
        scan._engine()
    dialog = managed_qt_widget(SettingsDialog(app))
    assert not dialog._feature_checkboxes[XRAY_INSTANCE_ID].isChecked()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
