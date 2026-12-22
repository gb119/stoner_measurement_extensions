"""Run old motor steps through the installed provider and ordinary launcher."""

import json

import pytest
from stoner_measurement.app import MeasurementApp
from stoner_measurement.app_config import save_app_config
from stoner_measurement.core.serializer import sequence_from_json, sequence_to_json
from stoner_measurement.instruments import InstrumentDriverManager, MotorController
from stoner_measurement.plugins.command.make_safe import MakeSafeCommand
from stoner_measurement.scan.list_generator import ListScanGenerator
from stoner_measurement.ui.settings_dialog import SettingsDialog
from stoner_measurement_motor.controller import MotorControllerEngine
from stoner_measurement_motor.controller.config import save_motor_controller_config
from stoner_measurement_motor.instruments.simulated import SimulatedMotorController
from stoner_measurement_motor.instruments.thorlabs import (
    ThorlabsHDR50,
    ThorlabsKDC101KPRMTE,
)
from stoner_measurement_motor.plugins.monitor import MotorAngleMonitorPlugin
from stoner_measurement_motor.plugins.scan import MotorControllerScanPlugin
from stoner_measurement_motor.plugins.set_position import SetPositionCommand
from stoner_measurement_motor.plugins.sweep import MotorControllerSweepPlugin
from stoner_measurement_motor.provider import (
    MOTOR_INSTANCE_ID,
    MOTOR_PROVIDER,
    MOTOR_PROVIDER_ID,
)

_LEGACY_MODULES = {
    SetPositionCommand: "stoner_measurement.plugins.command.set_position",
    MotorControllerScanPlugin: "stoner_measurement.plugins.state_scan.motor_controller",
    MotorControllerSweepPlugin: "stoner_measurement.plugins.state_sweep.motor_controller",
    MotorAngleMonitorPlugin: "stoner_measurement.plugins.monitor.motor_controller",
}


def _legacy_paths(text):
    for plugin, module in _LEGACY_MODULES.items():
        text = text.replace(f"{plugin.__module__}:", f"{module}:")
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


def test_legacy_steps_and_panel_share_one_motor(launch, qtbot, monkeypatch):
    save_motor_controller_config({
        "connection": {"driver": "SimulatedMotorController", "transport": "Null (test)"},
        "polling_rate_hz": 0,
    })
    app = launch()
    engine = app._engine
    registry = app.controller_registry
    assert registry.provider(MOTOR_PROVIDER_ID) is MOTOR_PROVIDER
    motor = registry.require(MOTOR_INSTANCE_ID, MotorControllerEngine)
    controls = app._provider_controls[MOTOR_INSTANCE_ID]
    assert controls.panel._engine is MotorControllerEngine.instance() is motor
    assert controls.make_safe_action is controls.panel.make_safe_button.action
    assert app._toolbar.widgetForAction(controls.open_action) is not None
    assert not controls.open_action.icon().isNull()
    assert motor.connected_driver is None
    assert motor.preferred_driver_name == "SimulatedMotorController"

    position = app._plugin_manager.get("set_position")
    position.instance_name = "position"
    position.setpoint_expr = "0.02"
    scan = app._plugin_manager.get("motor_controller_scan")
    scan.instance_name = "scan"
    scan.scan_generator = ListScanGenerator(stages=[(0.04, True), (0.06, True)])
    restored = sequence_from_json(json.loads(_legacy_paths(json.dumps(sequence_to_json([position, scan])))))
    assert isinstance(restored[0], SetPositionCommand)
    assert isinstance(restored[1], MotorControllerScanPlugin)
    for step in restored:
        engine.add_plugin(step.instance_name, step)
    program = _legacy_paths(engine.generate_sequence_code(restored, {}))
    for step in restored:
        engine.namespace.pop(step.instance_name)
    failures = []
    engine.script_failed.connect(failures.append)
    with qtbot.waitSignal(engine.script_finished, timeout=8000):
        engine.run_script(program)
    assert not failures, failures
    assert isinstance(motor.connected_driver, SimulatedMotorController)
    assert motor.read_controller_state().reading.angle == pytest.approx(0.06, abs=0.005)

    for key, cls in (("motor_controller_sweep", MotorControllerSweepPlugin),
                     ("motor_angle_monitor", MotorAngleMonitorPlugin)):
        step = app._plugin_manager.get(key)
        assert isinstance(step, cls)
        step.sequence_engine = engine
        assert step._engine() is motor

    calls = []
    monkeypatch.setattr(motor, "make_safe", lambda: calls.append("safe"))
    safe = MakeSafeCommand.from_json({**MakeSafeCommand().to_json(), "temperature": False, "magnet": False})
    safe.sequence_engine = engine
    safe.execute()
    assert calls == ["safe"]
    controls.open_action.trigger()
    assert controls.panel.isVisible()
    controls.panel.close()
    assert motor.connected_driver is not None
    app.shutdown()
    assert motor.connected_driver is None


def test_installed_motor_drivers_keep_their_saved_names():
    manager = InstrumentDriverManager()
    manager.discover()
    drivers = manager.drivers_by_type(MotorController)

    assert drivers["SimulatedMotorController"] is SimulatedMotorController
    assert drivers["ThorlabsHDR50"] is ThorlabsHDR50
    assert drivers["ThorlabsKDC101KPRMTE"] is ThorlabsKDC101KPRMTE
    assert drivers["ThorlabsKDC101KPRMTE"].display_name() == "Thorlabs KDC 101 KPRMTE"


def test_legacy_motor_checkbox_and_explicit_profile(launch, managed_qt_widget):
    save_app_config({"features": {MOTOR_INSTANCE_ID: False}})
    app = launch()
    assert MOTOR_INSTANCE_ID not in app._provider_controls
    assert app._plugin_manager.get("set_position") is None
    dialog = managed_qt_widget(SettingsDialog(app))
    assert not dialog._feature_checkboxes[MOTOR_INSTANCE_ID].isChecked()
    app.shutdown()

    save_app_config({
        "features": {MOTOR_INSTANCE_ID: False},
        "controller_profiles": {"version": 1, "active": "rig", "profiles": {
            "rig": {"instances": {"rotation": {"provider_id": MOTOR_PROVIDER_ID}}},
        }},
    })
    app = launch()
    assert MOTOR_INSTANCE_ID not in app._provider_controls
    motor = app.controller_registry.require("rotation", MotorControllerEngine)
    step = app._plugin_manager.get("motor_controller_scan")
    assert app._plugin_is_visible("motor_controller_scan", step)
    step.sequence_engine = app._engine
    assert step._engine() is motor


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
