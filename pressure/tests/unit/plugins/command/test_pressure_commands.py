"""Tests for pressure-related command plugins."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from qtpy.QtWidgets import QLineEdit
from stoner_measurement_pressure.plugins import set_flow
from stoner_measurement_pressure.plugins.gauge_channel import PressureGaugeChannelCommand
from stoner_measurement_pressure.plugins.set_flow import PressureSetFlowCommand

from stoner_measurement.plugins.base_plugin import BasePlugin
from stoner_measurement.ui.widgets import SISpinBox


class _FakePressureEngine:
    def __init__(self) -> None:
        self.connected_mfc_driver = object()
        self.flow_calls: list[tuple[int, float]] = []
        self.gauge_calls: list[tuple[int, bool]] = []
        self.state = SimpleNamespace(
            flow_actual={2: 2.5},
            flow_setpoints={2: 2.5},
        )

    def set_flow_rate(self, channel: int, value: float) -> None:
        self.flow_calls.append((channel, value))

    def set_gauge_channel_enabled(self, channel: int, enabled: bool) -> None:
        self.gauge_calls.append((channel, enabled))

    def read_controller_state(self):
        return self.state

    def get_engine_state(self):
        return self.state


def test_pressure_set_flow_executes_runtime_expressions(monkeypatch, qapp, engine):
    fake = _FakePressureEngine()
    monkeypatch.setattr(
        "stoner_measurement_pressure.plugins.set_flow.PressureControllerEngine",
        type("_FakePCE", (), {"instance": staticmethod(lambda: fake)}),
    )
    command = PressureSetFlowCommand()
    command.channel_expr = "flow_channel"
    command.setpoint_expr = "base_flow * 2"
    command.wait_expr = "False"
    engine.add_plugin("set_flow", command)
    engine._namespace.update({"flow_channel": 2, "base_flow": 1.25})  # noqa: SLF001
    command.execute()
    assert fake.flow_calls == [(2, 2.5)]


def test_pressure_gauge_channel_executes_runtime_expressions(monkeypatch, qapp, engine):
    fake = _FakePressureEngine()
    monkeypatch.setattr(
        "stoner_measurement_pressure.plugins.gauge_channel.PressureControllerEngine",
        type("_FakePCE", (), {"instance": staticmethod(lambda: fake)}),
    )
    command = PressureGaugeChannelCommand()
    command.channel_expr = "selected_channel"
    command.enabled_expr = "not should_disable"
    engine.add_plugin("set_gauge", command)
    engine._namespace.update({"selected_channel": 3, "should_disable": False})  # noqa: SLF001
    command.execute()
    assert fake.gauge_calls == [(3, True)]


def test_pressure_set_flow_config_widget_updates_expressions(qapp):
    command = PressureSetFlowCommand()
    widget = command.config_widget()
    channel = widget.findChild(SISpinBox, "mfc_channel_expression")
    setpoint = widget.findChild(SISpinBox, "setpoint_expression")
    wait = widget.findChild(QLineEdit, "wait_expression")
    channel.lineEdit().setText("selected_channel")
    channel.editingFinished.emit()
    setpoint.lineEdit().setText("base_flow * 2")
    setpoint.editingFinished.emit()
    wait.setText("do_wait")
    wait.editingFinished.emit()
    assert command.channel_expr == "selected_channel"
    assert command.setpoint_expr == "base_flow * 2"
    assert command.wait_expr == "do_wait"


def test_pressure_gauge_command_has_pressure_feature(qapp):
    command = PressureGaugeChannelCommand()
    assert command.required_controller_providers == frozenset({"stoner_measurement.pressure"})


class _FlowEngine:
    def __init__(self, states):
        self.connected_mfc_driver = object()
        self.states = states
        self.index = 0
        self.calls = []

    def read_controller_state(self):
        state = self.get_engine_state()
        self.index += 1
        return state

    def get_engine_state(self):
        return self.states[min(self.index, len(self.states) - 1)]

    def set_flow_rate(self, channel, value):
        self.calls.append(("flow", channel, value))


def test_flow_waits_until_actual_is_within_configured_tolerance(monkeypatch, qapp, engine):
    pending = SimpleNamespace(flow_actual={2: 3.0}, flow_setpoints={2: 5.0})
    reached = SimpleNamespace(flow_actual={2: 4.95}, flow_setpoints={2: 5.0})
    fake = _FlowEngine([pending, reached])
    monkeypatch.setattr(set_flow, "PressureControllerEngine", SimpleNamespace(instance=lambda: fake))
    monkeypatch.setattr("stoner_measurement.plugins.command.set_engine_state.time.sleep", lambda _: None)
    command = PressureSetFlowCommand()
    command.channel = 2
    command.setpoint_expr = "requested_flow"
    command.tolerance_expr = "flow_tolerance"
    engine.add_plugin("set_flow", command)
    engine._namespace.update({"requested_flow": 5.0, "flow_tolerance": 0.1})  # noqa: SLF001

    command.execute()

    assert fake.calls == [("flow", 2, 5.0)]
    assert fake.index == 2
    assert command.output_value("Flow") == 4.95
    assert command.output_value("At Target") == 1.0


def test_legacy_flow_json_restores_runtime_expressions(qapp):
    data = PressureSetFlowCommand().to_json()
    data.pop("setpoint_expr")
    data.pop("wait_expr")
    data.pop("tolerance_expr")
    data["channel_expr"] = "selected_channel"
    data["flow_expr"] = "base_flow * 2"

    restored = BasePlugin.from_json(data)

    assert isinstance(restored, PressureSetFlowCommand)
    assert restored.channel_expr == "selected_channel"
    assert restored.setpoint_expr == "base_flow * 2"
    assert restored.wait_expr == "True"


@pytest.mark.parametrize("status", ["error", "disconnected", "stopped"])
@pytest.mark.parametrize("during_wait", [False, True])
def test_commands_abort_failed_snapshot(status, during_wait, monkeypatch, qapp):
    failed = SimpleNamespace(engine_status=status)
    healthy = SimpleNamespace(engine_status="polling")
    engine = SimpleNamespace(get_engine_state=lambda: failed)
    engine._state_updates = SimpleNamespace(revision=0, wait=lambda *args: True)
    command = PressureSetFlowCommand()
    monkeypatch.setattr(command, "_ensure_engine", lambda: engine)
    monkeypatch.setattr(command, "_set_target", lambda *args: None)
    monkeypatch.setattr(command, "_read_state", lambda *args: healthy if during_wait else failed)
    monkeypatch.setattr(command, "_target_reached", lambda *args: False)
    monkeypatch.setattr(command, "eval_float", lambda *args: 1)
    monkeypatch.setattr(command, "eval", lambda *args: True)
    command._final_values = {"previous success": 1}
    with pytest.raises(RuntimeError, match=f"is {status}"):
        command.execute()
    assert command._final_values == {}
    assert not command.timed_out


def test_flow_expressions_round_trip(qapp):
    command = PressureSetFlowCommand()
    command.channel_expr = "selected_channel"
    command.setpoint_expr = "requested_target"
    command.wait_expr = "wait_for_it"
    restored = BasePlugin.from_json(command.to_json())
    assert restored.channel_expr == "selected_channel"
    assert restored.setpoint_expr == "requested_target"
    assert restored.wait_expr == "wait_for_it"
