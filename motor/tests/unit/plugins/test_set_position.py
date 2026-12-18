"""Tests for engine-state command plugins."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest
from qtpy.QtCore import QObject, Signal
from stoner_measurement.core.controller_polling import ControllerUpdates
from stoner_measurement.instruments.motor_controller import MotorMoveDirection
from stoner_measurement.plugins.base_plugin import BasePlugin
from stoner_measurement_motor.plugins.set_position import SetPositionCommand


class _StateEngine:
    def __init__(self, states, *, driver_attribute: str = "connected_driver") -> None:
        setattr(self, driver_attribute, object())
        self.states = list(states)
        self.index = 0
        self.calls = []

    def read_controller_state(self):
        state = self.states[min(self.index, len(self.states) - 1)]
        self.index += 1
        return state

    def get_engine_state(self):
        return self.states[min(self.index, len(self.states) - 1)]

    def move_to_angle(self, value, *, direction):
        self.calls.append(("position", value, direction))



def test_position_passes_configured_direction(monkeypatch, qapp, engine):
    state = SimpleNamespace(
        reading=SimpleNamespace(angle=45.0, angular_rate=0.0),
        target_angle=45.0, at_target=True, stable=True,
    )
    fake = _StateEngine([state])
    command = SetPositionCommand()
    monkeypatch.setattr(command, "_ensure_engine", lambda: fake)
    command.direction = MotorMoveDirection.COUNTERCLOCKWISE
    command.setpoint_expr = "45"
    engine.add_plugin("set_position", command)

    command.execute()

    assert fake.calls == [("position", 45.0, MotorMoveDirection.COUNTERCLOCKWISE)]
    assert command.output_value("Position") == 45.0
    assert command.output_value("Stable") == 1.0




@pytest.mark.parametrize(
    ("command", "attribute", "value"),
    [
        (SetPositionCommand(), "direction", MotorMoveDirection.CLOCKWISE),
    ],
)
def test_specific_settings_round_trip(qapp, command, attribute, value):
    setattr(command, attribute, value)
    command.setpoint_expr = "requested_target"
    command.wait_expr = "wait_for_it"

    restored = BasePlugin.from_json(command.to_json())

    assert getattr(restored, attribute) == value
    assert restored.setpoint_expr == "requested_target"
    assert restored.wait_expr == "wait_for_it"


def test_position_wait_wakes_on_published_state_without_extra_read(qapp, engine, monkeypatch):
    pending = SimpleNamespace(reading=SimpleNamespace(angle=0.0, angular_rate=0.0),
                              target_angle=45.0, at_target=False, stable=False)
    reached = SimpleNamespace(reading=SimpleNamespace(angle=45.0, angular_rate=0.0),
                              target_angle=45.0, at_target=True, stable=True)
    fake = _StateEngine([pending])
    class Publisher(QObject):
        state_updated = Signal(object)

    publisher = Publisher()
    fake._state_updates = ControllerUpdates(publisher)
    command = SetPositionCommand()
    command.setpoint_expr = "45"
    engine.add_plugin("set_position", command)
    monkeypatch.setattr(command, "_ensure_engine", lambda: fake)

    def publish():
        time.sleep(0.05)
        fake.states = [reached]
        publisher.state_updated.emit(reached)

    worker = threading.Thread(target=publish)
    worker.start()
    started = time.monotonic()
    try:
        command.execute()
    finally:
        worker.join()
    assert time.monotonic() - started < 0.4
    assert fake.index == 1
    assert command.output_value("At Target") == 1.0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "--pdb"]))
