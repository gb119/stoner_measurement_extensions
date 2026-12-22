"""Exercise installed pressure drivers and historical sequence paths."""

import json
from importlib.util import find_spec

import pytest
from qtpy.QtWidgets import QMessageBox
from stoner_measurement.core.serializer import sequence_from_json, sequence_to_json
from stoner_measurement.plugins.command.evaluate_expression import (
    EvaluateExpressionCommand,
)
from stoner_measurement.plugins.command.make_safe import MakeSafeCommand
from stoner_measurement_pressure.controller import PressureControllerEngine
from stoner_measurement_pressure.controller.config import (
    save_pressure_controller_config,
)
from stoner_measurement_pressure.instruments.simulated import (
    SimulatedMassFlowController,
    SimulatedPressureGaugeController,
)
from stoner_measurement_pressure.provider import PRESSURE_PROVIDER

_OLD_MODULES = {
    "stoner_measurement_pressure.plugins.monitor": "stoner_measurement.plugins.monitor.pressure_controller",
    "stoner_measurement_pressure.plugins.gauge_channel": "stoner_measurement.plugins.command.pressure_gauge_channel",
}


def _old_paths(text):
    for module, old in _OLD_MODULES.items():
        text = text.replace(f"{module}:", f"{old}:")
    return text.replace(
        "stoner_measurement_pressure.plugins.set_flow:PressureSetFlowCommand",
        "stoner_measurement.plugins.command:SetFlowCommand",
    )


def test_legacy_sequence_uses_the_shared_pressure_and_flow_sessions(managed_measurement_app, qtbot):
    save_pressure_controller_config({
        "connection": {"driver": "SimulatedPressureGaugeController", "transport": "Null (test)"},
        "mfc_connection": {"driver": "SimulatedMassFlowController", "transport": "Null (test)"},
        "polling_rate_hz": 0,
    })
    app = managed_measurement_app()
    registry = app.controller_registry
    engine = app._engine
    assert registry.provider(PRESSURE_PROVIDER.provider_id) is PRESSURE_PROVIDER
    service = registry.require("pressure", PressureControllerEngine)
    controls = app._provider_controls["pressure"]
    assert controls.panel._engine is service
    assert not controls.panel.isVisible()
    assert not controls.open_action.icon().isNull()
    assert controls.panel._chart_recording._engine is engine
    assert service.connected_driver is service.connected_mfc_driver is None

    monitor = app._plugin_manager.get("pressure_monitor")
    monitor.instance_name = "monitor_pressure"
    flow = app._plugin_manager.get("pressure_set_flow")
    flow.instance_name = "set_flow"
    flow.setpoint_expr = "1.25"
    flow.wait_expr = "False"
    gauge = app._plugin_manager.get("pressure_gauge_channel")
    gauge.instance_name = "switch_gauge"
    gauge.channel_expr = "2"
    gauge.enabled_expr = "False"

    read = EvaluateExpressionCommand()
    read.instance_name = "read_pressure"
    read.expression = "monitor_pressure.read(force_poll=True)"
    old_json = _old_paths(json.dumps(sequence_to_json([monitor, flow, gauge, read])))
    monitor, flow, gauge, read = sequence_from_json(json.loads(old_json))
    for step in (monitor, flow, gauge, read):
        engine.add_plugin(step.instance_name, step)
    assert monitor._engine() is service
    script = _old_paths(engine.generate_sequence_code([monitor, flow, gauge, read], {}))
    for step in (flow, gauge):
        engine.namespace.pop(step.instance_name)
    failures = []
    engine.script_failed.connect(failures.append)
    with qtbot.waitSignal(engine.script_finished, timeout=8000):
        engine.run_script(script)
    assert not failures, failures
    assert isinstance(service.connected_driver, SimulatedPressureGaugeController)
    assert isinstance(service.connected_mfc_driver, SimulatedMassFlowController)
    reading = read.value
    assert reading["flow_setpoint_1"] == pytest.approx(1.25)
    assert reading["gauge_enabled_2"] == 0.0
    assert reading["pressure_1"] > 0.0

    controls.open_action.trigger()
    controls.panel.close()
    assert service.connected_driver is not None
    assert service.connected_mfc_driver is not None
    make_safe = MakeSafeCommand()
    make_safe.temperature = make_safe.magnet = make_safe.motor = False
    make_safe.pressure = True
    make_safe = MakeSafeCommand.from_json(make_safe.to_json())
    make_safe.sequence_engine = engine
    make_safe.execute()
    qtbot.waitUntil(lambda: any(
        dialog.windowTitle() == "Make Safe" and "Pressure/power" in dialog.text()
        for dialog in app.findChildren(QMessageBox)
    ))
    app.shutdown()
    assert service.connected_driver is service.connected_mfc_driver is None


def test_pressure_and_xray_providers_can_share_the_launcher(managed_measurement_app):
    if find_spec("stoner_measurement_xray") is None:
        pytest.skip("Requires both optional extensions")

    app = managed_measurement_app()
    pressure = app._provider_controls["pressure"]
    xray = app._provider_controls["xray"]
    assert pressure.panel is not None
    assert xray.panel is None
    assert pressure.open_action is not xray.open_action
    assert app._plugin_manager.get("pressure_monitor") is not None
    assert app._plugin_manager.get("xray_diffractometer_scan") is not None


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
