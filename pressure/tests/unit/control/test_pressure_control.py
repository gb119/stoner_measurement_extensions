"""Focused tests for the pressure controller engine additions."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from stoner_measurement_pressure.controller.engine import PressureControllerEngine
from stoner_measurement_pressure.instruments.simulated import (
    SimulatedMassFlowController,
    SimulatedPressureGaugeController,
)


@pytest.fixture(autouse=True)
def cleanup_pressure_engine():
    engine = PressureControllerEngine._singleton  # pylint: disable=protected-access
    if engine is not None:
        engine.shutdown()
    yield
    engine = PressureControllerEngine._singleton  # pylint: disable=protected-access
    if engine is not None:
        engine.shutdown()


def test_pressure_engine_reads_pressure_and_flow_state(qapp):
    _ = qapp
    engine = PressureControllerEngine.instance()
    engine.connect_instrument(SimulatedPressureGaugeController())
    engine.connect_mfc_instrument(SimulatedMassFlowController())
    state = engine.read_controller_state()
    assert state is not None
    assert state.readings
    assert state.flow_actual
    assert state.mfc_driver_name == "SimulatedMassFlowController"


def test_pressure_engine_can_toggle_gauge_channel(qapp):
    _ = qapp
    engine = PressureControllerEngine.instance()
    engine.connect_instrument(SimulatedPressureGaugeController())
    engine.set_gauge_channel_enabled(2, False)
    state = engine.read_controller_state()
    assert state is not None
    assert state.gauge_channel_enabled[2] is False
    assert state.readings[2].value is None


def test_pressure_engine_can_set_flow_and_target_pressure(qapp):
    _ = qapp
    engine = PressureControllerEngine.instance()
    engine.connect_mfc_instrument(SimulatedMassFlowController())
    engine.set_flow_rate(1, 1.2)
    engine.set_target_pressure(2, 3.4)
    state = engine.read_controller_state()
    assert state is not None
    assert state.flow_setpoints[1] == pytest.approx(1.2)
    assert state.target_pressures[2] == pytest.approx(3.4)


def test_flow_snapshot_does_not_poll_or_publish_gauge_data(qapp, monkeypatch):
    engine = PressureControllerEngine()
    snapshots = []
    engine.publisher.state_updated.connect(snapshots.append)
    monkeypatch.setattr(engine, "_mfc_driver", SimpleNamespace(
        get_capabilities=lambda: SimpleNamespace(channel_count=1),
        read_actual_value=lambda **kwargs: 2.5,
        read_setpoint=lambda **kwargs: 2.5,
        read_unit=lambda **kwargs: "sccm",
    ))
    monkeypatch.setattr(engine, "_read_pressure_values", lambda *_: pytest.fail("Gauge polled"))
    try:
        state = engine.read_flow_state()
        assert state.flow_actual == {1: 2.5}
        assert state.flow_setpoints == {1: 2.5}
        assert not state.readings and not state.interlocks
        assert not snapshots
    finally:
        engine._mfc_driver = None  # noqa: SLF001
        engine.shutdown()


def test_polling_rate_clamps_converts_and_disables(qapp):
    engine = PressureControllerEngine()
    try:
        engine.set_polling_rate(2.5)
        assert engine.configuration_dict()["polling_rate_hz"] == pytest.approx(2.5)
        assert engine._timer.interval() == 400
        engine.set_polling_rate(0.0)
        assert not engine._timer.isActive()
        engine.set_polling_rate(20.0)
        assert engine.polling_rate_hz == 10.0
        assert engine._timer.interval() == 100
    finally:
        engine.shutdown()
