"""Tests for engine-backed temperature and magnet state plugins."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from stoner_measurement.instruments.motor_controller import MotorMoveDirection
from stoner_measurement_motor.plugins import shared as motor_module
from stoner_measurement_motor.plugins.monitor import MotorAngleMonitorPlugin
from stoner_measurement_motor.plugins.scan import MotorControllerScanPlugin
from stoner_measurement_motor.plugins.sweep import MotorControllerSweepPlugin


class _FakeDriverManager:
    def __init__(self, names):
        self._names = names

    def discover(self) -> None:
        pass

    def drivers_by_type(self, _instrument_type):
        return {name: object for name in self._names}


def _manager_factory(*names):
    return lambda: _FakeDriverManager(names)


class _FakeMotorEngine:
    def __init__(self) -> None:
        self.connected_driver = object()
        self.connected_driver_name = "SimulatedMotorController"
        self.connected_transport_name = "Null (test)"
        self.connected_address = ""
        self.preferred_driver_name = "PersistedMotorDriver"
        self.preferred_transport_name = "GPIB"
        self.preferred_address = "GPIB0::5::INSTR"
        self.connect_calls: list[tuple[str, str, str]] = []
        self.velocity_calls: list[float] = []
        self.acceleration_calls: list[float] = []
        self.move_calls: list[tuple[float, MotorMoveDirection]] = []
        self.read_calls = 0
        self.disconnect_calls = 0
        self.state_cache_age_seconds = 0.0
        self.polling_rate_hz = 1.0
        self._state = SimpleNamespace(
            reading=SimpleNamespace(
                angle=12.5,
                target_angle=15.0,
                moving=True,
                angular_rate=2.5,
                move_direction="shortest",
            ),
            target_angle=15.0,
            velocity=5.0,
            acceleration=10.0,
            at_target=True,
            stable=False,
            move_direction="shortest",
        )

    def connect_driver(self, driver_name: str, transport_name: str, address: str) -> None:
        self.connect_calls.append((driver_name, transport_name, address))

    def connect_preferred_driver(self) -> None:
        self.connect_calls.append(
            (
                self.preferred_driver_name,
                self.preferred_transport_name,
                self.preferred_address,
            )
        )
        self.connected_driver = object()

    def read_controller_state(self):
        self.read_calls += 1
        return self._state

    def get_engine_state(self):
        return self._state

    def disconnect_instrument(self) -> None:
        self.disconnect_calls += 1

    def set_velocity(self, value: float) -> None:
        self.velocity_calls.append(float(value))

    def set_acceleration(self, value: float) -> None:
        self.acceleration_calls.append(float(value))

    def move_to_angle(self, value: float, *, direction: MotorMoveDirection) -> None:
        self.move_calls.append((float(value), direction))


def test_motor_controller_is_at_target_refreshes_stale_cache(monkeypatch, qapp):
    engine = _FakeMotorEngine()
    engine.state_cache_age_seconds = 6.0
    monkeypatch.setattr(
        motor_module,
        "MotorControllerEngine",
        type("FakeMotorControllerEngine", (), {"instance": staticmethod(lambda: engine)}),
    )

    plugin = MotorControllerScanPlugin()

    assert plugin.is_at_target() is True
    assert engine.read_calls == 1


def test_motor_controller_is_at_target_uses_fresh_cache(monkeypatch, qapp):
    engine = _FakeMotorEngine()
    monkeypatch.setattr(
        motor_module,
        "MotorControllerEngine",
        type("FakeMotorControllerEngine", (), {"instance": staticmethod(lambda: engine)}),
    )

    assert MotorControllerScanPlugin().is_at_target() is True
    assert engine.read_calls == 0


def test_motor_controller_scan_plugin_uses_direction_and_fixed_velocity(monkeypatch, qapp):
    engine = _FakeMotorEngine()
    monkeypatch.setattr(
        motor_module,
        "MotorControllerEngine",
        type("FakeMotorControllerEngine", (), {"instance": staticmethod(lambda: engine)}),
    )

    plugin = MotorControllerScanPlugin()
    plugin.velocity = 7.5
    plugin.acceleration = 12.0
    plugin.direction = MotorMoveDirection.COUNTERCLOCKWISE

    plugin.configure()
    plugin.set_state(33.0)

    assert engine.velocity_calls == [7.5, 7.5]
    assert engine.acceleration_calls == [12.0, 12.0]
    assert engine.move_calls == [(33.0, MotorMoveDirection.COUNTERCLOCKWISE)]


def test_motor_controller_sweep_plugin_uses_rate_instead_of_fixed_velocity(monkeypatch, qapp):
    engine = _FakeMotorEngine()
    monkeypatch.setattr(
        motor_module,
        "MotorControllerEngine",
        type("FakeMotorControllerEngine", (), {"instance": staticmethod(lambda: engine)}),
    )

    plugin = MotorControllerSweepPlugin()
    plugin.velocity = 9.0
    plugin.acceleration = 14.0
    plugin.direction = MotorMoveDirection.CLOCKWISE

    plugin.configure()
    plugin.set_rate(0.5)
    plugin.set_target(22.0)

    assert engine.velocity_calls == [0.5]
    assert engine.acceleration_calls == [14.0, 14.0]
    assert engine.move_calls == [(22.0, MotorMoveDirection.CLOCKWISE)]


def test_motor_controller_sweep_settings_hide_fixed_velocity_control(qapp):
    plugin = MotorControllerSweepPlugin()

    widget = plugin._plugin_config_tabs()

    assert widget._direction_combo.currentData() is MotorMoveDirection.SHORTEST
    assert not hasattr(widget, "_velocity_spin")


def test_motor_controller_plugin_connects_with_persisted_engine_settings(monkeypatch, qapp):
    engine = _FakeMotorEngine()
    engine.connected_driver = None
    monkeypatch.setattr(
        motor_module,
        "MotorControllerEngine",
        type("FakeMotorControllerEngine", (), {"instance": staticmethod(lambda: engine)}),
    )

    plugin = MotorControllerScanPlugin()
    plugin.connect()

    assert engine.connect_calls == [("PersistedMotorDriver", "GPIB", "GPIB0::5::INSTR")]
    assert engine.connected_driver is not None


def test_engine_backed_scan_and_sweep_disconnect_leave_shared_hardware_connected(monkeypatch, qapp):
    plugin_groups = (
        (
            motor_module,
            "MotorControllerEngine",
            _FakeMotorEngine(),
            (MotorControllerScanPlugin, MotorControllerSweepPlugin),
        ),
    )

    for module, engine_class_name, engine, plugin_classes in plugin_groups:
        engine.connected_driver = object()
        monkeypatch.setattr(
            module,
            engine_class_name,
            type(f"Fake{engine_class_name}", (), {"instance": staticmethod(lambda engine=engine: engine)}),
        )
        for plugin_class in plugin_classes:
            plugin_class().disconnect()

        assert engine.disconnect_calls == 0
        assert engine.connected_driver is not None


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "--pdb"]))


def test_motor_controller_sweep_defaults_to_per_second_rate_timing(qapp):
    plugin = MotorControllerSweepPlugin()
    assert plugin.sweep_rate_time_scale_seconds == 1.0
    assert plugin.sweep_timeout_factor == 2.0


def test_motor_angle_monitor_plugin_reports_engine_values(monkeypatch, qapp):
    engine = _FakeMotorEngine()
    from stoner_measurement_motor.plugins import monitor as motor_monitor_module

    monkeypatch.setattr(
        motor_monitor_module,
        "MotorControllerEngine",
        type("FakeMotorControllerEngine", (), {"instance": staticmethod(lambda: engine)}),
    )

    plugin = MotorAngleMonitorPlugin()
    plugin.connect()
    values = plugin.read(force_poll=True)

    assert engine.read_calls >= 1
    assert values == {
        "angle": 12.5,
        "target_angle": 15.0,
        "moving": 1.0,
        "angular_rate": 2.5,
        "at_target": 1.0,
        "stable": 0.0,
    }
    assert plugin.reported_values()["motor_angle_monitor:Angle"] == "motor_angle_monitor.angle"
